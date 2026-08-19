/**
 * TikTok Video & Audio Downloader - Frontend Controller
 */

document.addEventListener('DOMContentLoaded', () => {
    
    // Element References
    const urlInput = document.getElementById('urlInput');
    const clearBtn = document.getElementById('clearBtn');
    const pasteBtn = document.getElementById('pasteBtn');
    const analyzeBtn = document.getElementById('analyzeBtn');
    
    const alertBox = document.getElementById('alertBox');
    const alertMessage = document.getElementById('alertMessage');
    
    const skeletonCard = document.getElementById('skeletonCard');
    const resultCard = document.getElementById('resultCard');
    
    // Result Card Elements
    const mediaCover = document.getElementById('mediaCover');
    const mediaDuration = document.getElementById('mediaDuration');
    const playPreviewBtn = document.getElementById('playPreviewBtn');
    const authorAvatar = document.getElementById('authorAvatar');
    const authorNickname = document.getElementById('authorNickname');
    const authorUsername = document.getElementById('authorUsername');
    const videoTitle = document.getElementById('videoTitle');
    const postTypeBadge = document.getElementById('postTypeBadge');
    
    const statViews = document.getElementById('statViews');
    const statLikes = document.getElementById('statLikes');
    const statComments = document.getElementById('statComments');
    const statShares = document.getElementById('statShares');
    
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    const videoTabBtn = document.getElementById('videoTabBtn');
    const imagesTabBtn = document.getElementById('imagesTabBtn');
    const imagesGrid = document.getElementById('imagesGrid');
    
    const triggerDownloadBtn = document.getElementById('triggerDownloadBtn');
    const downloadBtnText = document.getElementById('downloadBtnText');
    const downloadStatus = document.getElementById('downloadStatus');

    // App State
    let currentMetadata = null;
    let activeFormat = 'video'; // 'video' | 'audio' | 'images'
    let activeQuality = '720p';  // '1080p60' | '1080p' | '720p' | '480p' | 'original' | '320k' | '192k' | '128k'

    // Number Formatter (12345 -> 12.3K)
    function formatNumber(num) {
        if (!num || isNaN(num)) return '0';
        if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
        return num.toLocaleString();
    }

    // Time Formatter (seconds -> mm:ss)
    function formatDuration(seconds) {
        if (!seconds || isNaN(seconds)) return '00:00';
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }

    // UI Helpers
    function showAlert(msg) {
        alertMessage.textContent = msg;
        alertBox.classList.remove('hidden');
    }

    function hideAlert() {
        alertBox.classList.add('hidden');
    }

    function toggleClearBtn() {
        if (urlInput.value.trim().length > 0) {
            clearBtn.classList.remove('hidden');
        } else {
            clearBtn.classList.add('hidden');
        }
    }

    // Event Listeners for Input Controls
    urlInput.addEventListener('input', () => {
        hideAlert();
        toggleClearBtn();
    });

    clearBtn.addEventListener('click', () => {
        urlInput.value = '';
        toggleClearBtn();
        urlInput.focus();
        hideAlert();
    });

    pasteBtn.addEventListener('click', async () => {
        try {
            const text = await navigator.clipboard.readText();
            if (text) {
                urlInput.value = text.trim();
                toggleClearBtn();
                hideAlert();
            }
        } catch (err) {
            showAlert('Khái niệm trình duyệt không cho phép dán tự động. Vui lòng nhấn Ctrl+V để dán.');
        }
    });

    // Analyze Action
    analyzeBtn.addEventListener('click', handleAnalyze);
    urlInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleAnalyze();
    });

    async function handleAnalyze() {
        const rawUrl = urlInput.value.trim();
        if (!rawUrl) {
            showAlert('Vui lòng dán liên kết TikTok để bắt đầu phân tích.');
            urlInput.focus();
            return;
        }

        hideAlert();
        resultCard.classList.add('hidden');
        skeletonCard.classList.remove('hidden');

        // Loading button state
        analyzeBtn.disabled = true;
        const btnText = analyzeBtn.querySelector('.btn-text');
        const btnSpinner = analyzeBtn.querySelector('.btn-spinner');
        btnText.classList.add('hidden');
        btnSpinner.classList.remove('hidden');

        try {
            const response = await fetch('/api/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: rawUrl })
            });

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(result.detail || 'Không thể phân tích dữ liệu từ liên kết này.');
            }

            currentMetadata = result.data;
            renderPreview(currentMetadata);
        } catch (err) {
            showAlert(err.message || 'Đã xảy ra lỗi kết nối với máy chủ.');
        } finally {
            skeletonCard.classList.add('hidden');
            analyzeBtn.disabled = false;
            btnText.classList.remove('hidden');
            btnSpinner.classList.add('hidden');
        }
    }

    // Render Preview Data into DOM
    function renderPreview(data) {
        mediaCover.src = data.cover || 'https://images.unsplash.com/photo-1611162617213-7d7a39e9b1d7?w=600';
        mediaDuration.textContent = formatDuration(data.duration);
        
        const videoUrl = data.download_urls.video_nowatermark || data.download_urls.video_watermark;
        playPreviewBtn.href = videoUrl || '#';

        authorAvatar.src = data.author.avatar;
        authorNickname.textContent = data.author.nickname;
        authorUsername.textContent = data.author.username;
        videoTitle.textContent = data.title;

        statViews.textContent = formatNumber(data.stats.views);
        statLikes.textContent = formatNumber(data.stats.likes);
        statComments.textContent = formatNumber(data.stats.comments);
        statShares.textContent = formatNumber(data.stats.shares);

        // Check if Image Post / Photo Slideshow
        if (data.is_image_post && data.images && data.images.length > 0) {
            postTypeBadge.classList.remove('hidden');
            imagesTabBtn.classList.remove('hidden');

            // Render Images Gallery
            imagesGrid.innerHTML = '';
            data.images.forEach((imgUrl, index) => {
                const card = document.createElement('div');
                card.className = 'img-item-card';
                card.innerHTML = `
                    <img src="${imgUrl}" alt="Photo ${index + 1}" loading="lazy" />
                    <a href="${imgUrl}" target="_blank" download="TikTok_Photo_${index + 1}.jpg">Tải Ảnh ${index + 1}</a>
                `;
                imagesGrid.appendChild(card);
            });

            // Default to Images Tab for photo posts
            switchTab('images');
        } else {
            postTypeBadge.classList.add('hidden');
            imagesTabBtn.classList.add('hidden');
            switchTab('video');
        }

        resultCard.classList.remove('hidden');
        resultCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    // Format Tab Switcher
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.dataset.tab;
            switchTab(tabName);
        });
    });

    function switchTab(tabName) {
        activeFormat = tabName;
        
        tabBtns.forEach(b => b.classList.toggle('active', b.dataset.tab === tabName));
        
        tabContents.forEach(content => {
            if (content.id === `${tabName}Options`) {
                content.classList.add('active');
            } else {
                content.classList.remove('active');
            }
        });

        // Set default quality for tab
        if (tabName === 'video') {
            const activeCard = document.querySelector('#videoOptions .preset-card.active') || document.querySelector('#videoOptions .preset-card');
            activeQuality = activeCard ? activeCard.dataset.quality : '720p';
        } else if (tabName === 'audio') {
            const activeCard = document.querySelector('#audioOptions .preset-card.active') || document.querySelector('#audioOptions .preset-card');
            activeQuality = activeCard ? activeCard.dataset.quality : '192k';
        }

        updateDownloadBtnText();
    }

    // Preset Selection Listeners
    document.querySelectorAll('.preset-card').forEach(card => {
        card.addEventListener('click', (e) => {
            const parent = card.closest('.options-panel');
            parent.querySelectorAll('.preset-card').forEach(c => c.classList.remove('active'));
            card.classList.add('active');

            activeQuality = card.dataset.quality;
            updateDownloadBtnText();
        });
    });

    function updateDownloadBtnText() {
        if (activeFormat === 'video') {
            let qLabel = activeQuality === 'original' ? 'Gốc' : activeQuality;
            if (activeQuality === '1080p60') qLabel = '1080p 60fps';
            downloadBtnText.textContent = `Tải Video MP4 (${qLabel})`;
            triggerDownloadBtn.classList.remove('hidden');
        } else if (activeFormat === 'audio') {
            downloadBtnText.textContent = `Tải Nhạc MP3 (${activeQuality})`;
            triggerDownloadBtn.classList.remove('hidden');
        } else if (activeFormat === 'images') {
            downloadBtnText.textContent = `Tải Nhạc Nền MP3 Bài Viết`;
            triggerDownloadBtn.classList.remove('hidden');
        }
    }

    // Trigger Download Handler
    triggerDownloadBtn.addEventListener('click', () => {
        if (!currentMetadata) {
            showAlert('Chưa có thông tin media để tải xuống.');
            return;
        }

        let directUrl = null;
        let downloadType = activeFormat;

        if (activeFormat === 'video') {
            directUrl = currentMetadata.download_urls.video_nowatermark || currentMetadata.download_urls.video_watermark;
        } else if (activeFormat === 'audio' || activeFormat === 'images') {
            directUrl = currentMetadata.download_urls.audio;
            downloadType = 'audio';
        }

        if (!directUrl) {
            showAlert(`Không tìm thấy link ${activeFormat} cho bài viết này.`);
            return;
        }

        // Build API Download Endpoint URL
        const downloadApiUrl = `/api/download?url=${encodeURIComponent(directUrl)}&type=${downloadType}&quality=${activeQuality}&title=${encodeURIComponent(currentMetadata.title)}`;

        // Show active streaming status animation
        downloadStatus.classList.remove('hidden');

        // Trigger browser download via invisible iframe/anchor link
        const tempLink = document.createElement('a');
        tempLink.href = downloadApiUrl;
        tempLink.setAttribute('download', '');
        document.body.appendChild(tempLink);
        tempLink.click();
        document.body.removeChild(tempLink);

        // Hide status message after delay
        setTimeout(() => {
            downloadStatus.classList.add('hidden');
        }, 5000);
    });

});
