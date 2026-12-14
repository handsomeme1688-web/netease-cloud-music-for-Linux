(() => {
    if (location.origin !== 'https://music.163.com' || location.pathname.replace(/\/$/, '') !== '/st/webplayer') return;
    const handler = window.webkit.messageHandlers.cacheSettings;
    const row = document.createElement('div');
    // The cache path lives in the desktop script world and a closed shadow tree.
    const root = row.attachShadow({mode: 'closed'});
    root.innerHTML = `
        <style>
            :host{display:block}
            .controls,.error{font-size:var(--music-setting-font-size,13px);
                line-height:var(--music-setting-line-height,20px);font-weight:400}
            .controls{display:grid;grid-template-columns:var(--music-setting-label-width,7em) minmax(0,1fr);
                align-items:start;column-gap:8px}
            .caption{display:flex;align-items:center;min-height:var(--music-setting-option-height,24px)}
            .controls:not(:first-of-type){margin-top:12px}
            .paths{display:flex;align-items:center;flex-wrap:wrap;gap:6px 8px;min-width:0;max-width:36rem}
            .paths input,.paths button{box-sizing:border-box;min-height:var(--music-setting-option-height,24px);
                font:inherit;color:inherit;background:transparent;border:1px solid var(--colorBlack8,#8886);border-radius:6px;padding:2px 8px}
            .paths input{flex:1 1 8em;min-width:0;text-overflow:ellipsis}
            button{cursor:pointer;white-space:nowrap}
            button:hover{background:#8882}
            .quality-options{display:flex;min-width:0;flex-wrap:wrap;gap:var(--music-setting-option-gap,8px 16px)}
            .quality-options label{position:relative;display:inline-flex;align-items:center;
                min-height:var(--music-setting-option-height,24px);
                gap:8px;white-space:nowrap;cursor:pointer}
            .quality-options input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}
            .radio-mark{box-sizing:border-box;display:grid;place-items:center;flex:none;width:16px;height:16px;
                border:1px solid var(--colorBlack7,#a3aab8);border-radius:50%}
            input:checked+.radio-mark{border-color:var(--colorPrimary1,#ff3348)}
            input:checked+.radio-mark::after{content:'';width:8px;height:8px;border-radius:50%;background:var(--colorPrimary1,#ff3348)}
            input:focus-visible+.radio-mark{outline:2px solid var(--colorPrimary1,#ff3348);outline-offset:2px}
            input:disabled~span{opacity:.55}
            .error:empty{display:none}
            .error:not(:empty){display:block;margin-top:6px;color:inherit}
        </style>
        <div class="controls">
            <label class="caption" for="directory">音乐缓存目录</label>
            <div class="paths">
                <input id="directory" type="text" readonly>
                <button type="button" class="choose">更改…</button>
                <button type="button" class="reset" hidden>恢复默认</button>
            </div>
        </div>
        <span class="error" role="status"></span>
        <div class="controls">
            <label class="caption" for="download-directory">音乐下载目录</label>
            <div class="paths">
                <input id="download-directory" type="text" readonly>
                <button type="button" class="download-choose">更改…</button>
                <button type="button" class="download-reset" hidden>恢复默认</button>
            </div>
        </div>
        <div class="controls">
            <span class="caption" id="download-quality-label">下载音质</span>
            <div class="quality-options" role="radiogroup" aria-labelledby="download-quality-label">
                ${[['mp3', '极高（MP3）'], ['flac', '无损（FLAC）'], ['jymaster', '超清母带'], ['sky', '沉浸环绕声']]
                    .map(([value, label]) => `<label><input type="radio" name="download-quality" value="${value}" disabled>
                        <span class="radio-mark" aria-hidden="true"></span><span>${label}</span></label>`).join('')}
            </div>
        </div>
        <div class="controls">
            <span class="caption" id="download-concurrency-label">同时下载数量</span>
            <div class="quality-options" role="radiogroup" aria-labelledby="download-concurrency-label">
                ${Array.from({length:10}, (_, index) => {
                    const count = index + 1;
                    return `<label><input type="radio" name="download-concurrency" value="${count}" aria-label="${count} 首" disabled>
                        <span class="radio-mark" aria-hidden="true"></span><span>${count}</span></label>`;
                }).join('')}
            </div>
        </div>
        <span class="download-error error" role="status"></span>`;
    const path = root.querySelector('#directory');
    const reset = root.querySelector('.reset');
    const status = root.querySelector('.error');
    const downloadPath = root.querySelector('#download-directory');
    const downloadReset = root.querySelector('.download-reset');
    const downloadChoices = root.querySelectorAll('input[type="radio"]');
    const downloadError = root.querySelector('.download-error');
    window.updateMusicCacheDirectory = (directory, custom, error) => {
        path.value = path.title = directory;
        reset.hidden = !custom;
        status.textContent = error;
    };
    window.updateMusicDownloadPreferences = (directory, format, custom, error, concurrency) => {
        downloadPath.value = downloadPath.title = directory;
        for (const radio of downloadChoices) {
            radio.checked = radio.value === (radio.name === 'download-quality' ? format : String(concurrency));
            radio.disabled = false;
        }
        downloadReset.hidden = !custom;
        downloadError.textContent = error;
    };
    for (const [button, action] of [[root.querySelector('.choose'), 'choose'], [reset, 'reset'],
        [root.querySelector('.download-choose'), 'download-choose'], [downloadReset, 'download-reset']]) {
        button.addEventListener('click', event => {
            if (event.isTrusted) handler.postMessage(action);
        });
    }
    for (const radio of downloadChoices) {
        radio.addEventListener('change', event => {
            const action = radio.name === 'download-quality' ? 'download-format:' : 'download-concurrency:';
            if (event.isTrusted && radio.checked) handler.postMessage(action + radio.value);
        });
    }
    const projectAbout = document.createElement('section');
    projectAbout.id = 'ncm-project-about';
    projectAbout.innerHTML = `
        <h3 class="about-title">关于本软件</h3>
        <div class="about web-about">
            <div class="ncm-update-options">
                <span class="version"></span>
                <button type="button" class="cmd-button cmd-button-outlineSec cmd-button-size-m cmd-button-outline-sec" disabled>
                    <span class="cmd-button-content">检查更新</span>
                </button>
                <label title="启动后及运行期间每小时向 GitHub 查询最新正式版">
                    <input type="checkbox" disabled><span aria-hidden="true"></span>自动检查更新
                </label>
            </div>
            <div class="ncm-update-status" role="status"></div>
            <section class="item"></section>
        </div>`;
    const version = projectAbout.querySelector('.version');
    const check = projectAbout.querySelector('button');
    const automatic = projectAbout.querySelector('input');
    const updateStatus = projectAbout.querySelector('.ncm-update-status');
    window.updateSoftwareStatus = (current, enabled, running, message) => {
        version.textContent = '当前版本 ' + current;
        automatic.checked = enabled;
        automatic.disabled = false;
        check.disabled = running;
        check.firstElementChild.textContent = running ? '正在检查…' : '检查更新';
        updateStatus.textContent = message;
    };
    check.addEventListener('click', event => {
        if (event.isTrusted) handler.postMessage('updates-check');
    });
    automatic.addEventListener('change', event => {
        if (event.isTrusted) handler.postMessage(automatic.checked ? 'updates-on' : 'updates-off');
    });
    const statement = document.createElement('p');
    statement.className = 'link ncm-project-statement';
    const source = document.createElement('a');
    source.href = 'https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux';
    source.target = '_blank';
    source.rel = 'noopener noreferrer';
    source.textContent = '项目源码与许可';
    statement.append('本软件由爱好者独立维护，仅供非商业使用。音乐、商标等权利归各自权利人所有。 ', source);
    projectAbout.querySelector('.item').append(statement);

    // Keep navigation in-page. Changing the URL hash would affect the web player's router.
    const tab = document.createElement('div');
    tab.id = 'ncm-project-tab';
    tab.className = 'cmd-anchor-link';
    tab.setAttribute('role', 'listitem');
    const link = document.createElement('a');
    link.className = 'cmd-anchor-link-title';
    link.textContent = link.title = '关于本软件';
    link.href = '#' + projectAbout.id;
    tab.append(link);
    function selectAbout(selected) {
        tab.parentElement?.classList.toggle('ncm-project-selected', selected);
        link.classList.toggle('cmd-anchor-link-title-active', selected);
        if (selected) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
    }
    link.addEventListener('click', event => {
        event.preventDefault();
        selectAbout(true);
        projectAbout.scrollIntoView({block: 'start'});
        check.focus({preventScroll: true});
    });
    document.addEventListener('click', event => {
        if (link.hasAttribute('aria-current') && !tab.contains(event.target) &&
            tab.parentElement?.contains(event.target)) selectAbout(false);
    }, true);
    new IntersectionObserver(([entry]) => {
        if (!entry.isIntersecting) selectAbout(false);
    }).observe(projectAbout);

    let reference;
    function mount() {
        const page = document.getElementById('page_pc_setting');
        if (!page) return;
        const about = page.querySelector('section#about');
        if (about?.querySelector('.web-about') && about.nextElementSibling !== projectAbout) {
            page.querySelector('#ncm-project-about')?.remove();
            projectAbout.className = about.className;
            about.after(projectAbout);
            handler.postMessage('updates-read');
        }
        if (about) {
            // The fixed header and the scrolling settings pane are siblings.
            const tabs = page.parentElement.querySelector('.cmd-anchor-link-wrapper');
            if (tabs && tab.parentNode !== tabs) {
                tabs.querySelector('#ncm-project-tab')?.remove();
                tabs.classList.add('ncm-settings-tabs');
                tabs.append(tab);
                selectAbout(false);
            }
        }
        const playback = page.querySelector('#play > .play');
        if (!playback) return;
        if (row.parentNode !== playback) {
            playback.appendChild(row);
            handler.postMessage('read');
            handler.postMessage('download-read');
        }
        const native = playback.querySelector('.cmd-radio-content') || playback.querySelector('.cmd-radio-addon');
        if (native && native !== reference) {
            reference = native;
            const font = getComputedStyle(native);
            playback.style.setProperty('--music-setting-font-size', font.fontSize);
            playback.style.setProperty('--music-setting-line-height', font.lineHeight);
        }
    }
    new MutationObserver(mount).observe(document.body, {childList: true, subtree: true});
    mount();
})();
