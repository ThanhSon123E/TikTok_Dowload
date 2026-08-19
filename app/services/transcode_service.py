import asyncio
import shutil
import logging
from typing import AsyncGenerator, Dict, List
import httpx

logger = logging.getLogger("transcode_service")

# Auto-initialize static_ffmpeg if installed
try:
    import static_ffmpeg
    static_ffmpeg.add_paths()
    logger.info("Initialized static_ffmpeg paths successfully.")
except Exception as err:
    logger.warning(f"static_ffmpeg not loaded: {err}")


class TranscodeService:
    """Service to handle real-time FFmpeg transcoding & stream proxying."""

    # Forced -pix_fmt yuv420p guarantees video rendering compatibility on all media players
    VIDEO_PRESETS: Dict[str, List[str]] = {
        "1080p60": ["-vf", "scale=-2:1080,fps=60", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "fast", "-c:a", "aac", "-b:a", "192k"],
        "1080p":   ["-vf", "scale=-2:1080",        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "fast", "-c:a", "aac", "-b:a", "192k"],
        "720p":    ["-vf", "scale=-2:720",         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-preset", "fast", "-c:a", "aac", "-b:a", "128k"],
        "480p":    ["-vf", "scale=-2:480",         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26", "-preset", "fast", "-c:a", "aac", "-b:a", "96k"],
    }

    AUDIO_PRESETS: Dict[str, List[str]] = {
        "320k": ["-vn", "-c:a", "libmp3lame", "-b:a", "320k"],
        "192k": ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"],
        "128k": ["-vn", "-c:a", "libmp3lame", "-b:a", "128k"],
    }

    @classmethod
    def is_ffmpeg_available(cls) -> bool:
        """Check if ffmpeg executable is accessible in system PATH."""
        return shutil.which("ffmpeg") is not None

    @classmethod
    def get_referer_for_url(cls, url: str) -> str:
        """Determine proper Referer header based on target CDN host."""
        if "tikwm.com" in url:
            return "https://www.tikwm.com/"
        return "https://www.tiktok.com/"

    @classmethod
    def build_ffmpeg_cmd(cls, input_url: str, media_type: str, quality: str) -> List[str]:
        """Build FFmpeg command list with User-Agent, Referer, and HTTP reconnect options."""
        ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        referer = cls.get_referer_for_url(input_url)
        headers_arg = f"Referer: {referer}\r\n"

        cmd = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel", "error",
            "-reconnect", "1",
            "-reconnect_at_eof", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", "5",
            "-user_agent", user_agent,
            "-headers", headers_arg,
            "-i", input_url
        ]

        if media_type == "video":
            preset = cls.VIDEO_PRESETS.get(quality, cls.VIDEO_PRESETS["720p"])
            cmd.extend(preset)
            # Fragmented MP4 format required for pipe streaming over HTTP
            cmd.extend(["-f", "mp4", "-movflags", "frag_keyframe+empty_moov", "pipe:1"])
        elif media_type == "audio":
            preset = cls.AUDIO_PRESETS.get(quality, cls.AUDIO_PRESETS["192k"])
            cmd.extend(preset)
            cmd.extend(["-f", "mp3", "pipe:1"])
        else:
            raise ValueError(f"Invalid media_type: {media_type}")

        return cmd

    @classmethod
    async def transcode_stream(
        cls, input_url: str, media_type: str, quality: str
    ) -> AsyncGenerator[bytes, None]:
        """
        Asynchronously transcodes input media stream via FFmpeg subprocess pipe.
        Yields chunked byte data directly into FastAPI StreamingResponse.
        """
        ffmpeg_ready = cls.is_ffmpeg_available()

        # If quality is "original" or ffmpeg is not available, stream directly
        if not ffmpeg_ready or (media_type == "video" and quality == "original"):
            logger.info("Direct proxying source stream.")
            async for chunk in cls.proxy_direct_stream(input_url):
                yield chunk
            return

        process = None
        try:
            cmd = cls.build_ffmpeg_cmd(input_url, media_type, quality)
            logger.info(f"Running FFmpeg command: {' '.join(cmd)}")

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            has_written = False
            chunk_size = 64 * 1024  # 64 KB chunks

            while True:
                data = await process.stdout.read(chunk_size)
                if not data:
                    break
                has_written = True
                yield data

            await process.wait()

            # If FFmpeg exited with error and produced zero output, fallback to direct proxy
            if process.returncode != 0 and not has_written:
                stderr_data = await process.stderr.read()
                logger.error(f"FFmpeg error (code {process.returncode}): {stderr_data.decode(errors='ignore')}. Falling back to direct stream.")
                async for chunk in cls.proxy_direct_stream(input_url):
                    yield chunk

        except (asyncio.CancelledError, GeneratorExit):
            logger.info("Media streaming client disconnected.")
            if process and process.returncode is None:
                try:
                    process.kill()
                except Exception:
                    pass
        except Exception as e:
            logger.error(f"Transcode exception: {e}. Falling back to direct proxy stream.")
            async for chunk in cls.proxy_direct_stream(input_url):
                yield chunk
        finally:
            if process and process.returncode is None:
                try:
                    process.terminate()
                    await process.wait()
                except Exception:
                    pass

    @classmethod
    async def proxy_direct_stream(cls, source_url: str) -> AsyncGenerator[bytes, None]:
        """Direct stream proxy when transcoding is not needed or source is directly streamed."""
        referer = cls.get_referer_for_url(source_url)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Referer": referer,
            "Accept": "*/*"
        }
        timeout_config = httpx.Timeout(60.0, connect=15.0)
        try:
            async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=timeout_config) as client:
                async with client.stream("GET", source_url) as response:
                    response.raise_for_status()
                    async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                        yield chunk
        except (asyncio.CancelledError, GeneratorExit):
            logger.info("Direct proxy client disconnected.")
        except Exception as e:
            logger.error(f"Error in proxy_direct_stream: {e}")
            try:
                headers_no_ref = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                    "Accept": "*/*"
                }
                async with httpx.AsyncClient(headers=headers_no_ref, follow_redirects=True, timeout=timeout_config) as client:
                    async with client.stream("GET", source_url) as resp:
                        resp.raise_for_status()
                        async for chunk in resp.aiter_bytes(chunk_size=64 * 1024):
                            yield chunk
            except (asyncio.CancelledError, GeneratorExit):
                pass
            except Exception as err:
                logger.error(f"Fallback proxy error: {err}")
