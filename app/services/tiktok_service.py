import re
import logging
from typing import Dict, Any, Optional, List
import httpx

logger = logging.getLogger("tiktok_service")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9,vi;q=0.8",
}

class TikTokService:
    """Service to parse TikTok video/slideshow URLs and extract metadata & direct media links without watermark."""

    @staticmethod
    def extract_clean_url(raw_url: str) -> str:
        """Extract valid TikTok URL from input string (handling raw text with surrounding links)."""
        url_match = re.search(r'https?://[^\s]+', raw_url.strip())
        if url_match:
            return url_match.group(0)
        return raw_url.strip()

    @classmethod
    async def resolve_url(cls, url: str) -> str:
        """Resolve shortened links (vt.tiktok.com, vm.tiktok.com) to full canonical URL."""
        clean_url = cls.extract_clean_url(url)
        if any(domain in clean_url for domain in ["vt.tiktok.com", "vm.tiktok.com", "/t/"]):
            async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=10.0) as client:
                try:
                    res = await client.head(clean_url)
                    return str(res.url)
                except Exception as e:
                    logger.warning(f"HEAD request failed for redirect resolution: {e}, trying GET")
                    try:
                        res = await client.get(clean_url)
                        return str(res.url)
                    except Exception as err:
                        logger.error(f"Failed to resolve URL redirect: {err}")
        return clean_url

    @classmethod
    async def analyze_video(cls, raw_url: str) -> Dict[str, Any]:
        """
        Analyze TikTok URL and extract metadata.
        Returns dictionary containing video metadata, author info, cover, direct video URL (no logo), and audio URL.
        """
        target_url = await cls.resolve_url(raw_url)
        logger.info(f"Analyzing TikTok URL: {target_url}")

        # Primary extraction using TikWM API gateway
        data = await cls._fetch_tikwm(target_url)
        if data:
            return data

        raise ValueError("Không thể bóc tách dữ liệu từ link TikTok này. Vui lòng kiểm tra lại đường dẫn hoặc thử lại sau.")

    @classmethod
    async def _fetch_tikwm(cls, target_url: str) -> Optional[Dict[str, Any]]:
        """Fetch metadata from TikWM public API service."""
        api_url = "https://www.tikwm.com/api/"
        
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as client:
            try:
                response = await client.post(api_url, data={"url": target_url, "hd": 1})
                if response.status_code != 200:
                    logger.warning(f"TikWM returned status {response.status_code}")
                    return None

                res_json = response.json()
                if res_json.get("code") != 0 or "data" not in res_json:
                    logger.warning(f"TikWM error message: {res_json.get('msg')}")
                    return None

                d = res_json["data"]

                # Detect if this is an Image Post / Photo Slideshow
                images: List[str] = d.get("images") or []
                is_image_post = len(images) > 0

                # Check video/audio links
                # Priority: 'play' is standard reliable no-watermark MP4 video stream
                video_no_watermark = d.get("play") or d.get("hdplay")
                if video_no_watermark and not video_no_watermark.startswith("http"):
                    video_no_watermark = f"https://www.tikwm.com{video_no_watermark}"

                watermark_video = d.get("wmplay")
                if watermark_video and not watermark_video.startswith("http"):
                    watermark_video = f"https://www.tikwm.com{watermark_video}"

                audio_url = d.get("music") or (d.get("music_info", {}).get("play") if isinstance(d.get("music_info"), dict) else None)
                if audio_url and not audio_url.startswith("http"):
                    audio_url = f"https://www.tikwm.com{audio_url}"

                author = d.get("author", {})
                nickname = author.get("nickname") or "TikTok User"
                username = author.get("unique_id") or "user"
                avatar = author.get("avatar") or "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150"

                cover = d.get("cover") or d.get("origin_cover")
                if cover and not cover.startswith("http"):
                    cover = f"https://www.tikwm.com{cover}"

                title = d.get("title") or f"TikTok Media by @{username}"
                duration = d.get("duration", 0)

                return {
                    "id": d.get("id") or "tiktok_media",
                    "title": title,
                    "duration": duration,
                    "cover": cover,
                    "is_image_post": is_image_post,
                    "images": images,
                    "author": {
                        "nickname": nickname,
                        "username": f"@{username}",
                        "avatar": avatar
                    },
                    "stats": {
                        "views": d.get("play_count", 0),
                        "likes": d.get("digg_count", 0),
                        "comments": d.get("comment_count", 0),
                        "shares": d.get("share_count", 0)
                    },
                    "download_urls": {
                        "video_nowatermark": video_no_watermark,
                        "video_watermark": watermark_video,
                        "audio": audio_url
                    }
                }
            except Exception as e:
                logger.error(f"Error fetching from TikWM: {e}")
                return None
