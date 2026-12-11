(() => {
    'use strict';

    const label = '我的音乐网盘';
    const path = '/cloudDisk';
    const iconPath = 'M7 21a5 5 0 0 1-1.52-9.76 6.64 6.64 0 0 1 12.89-.42A5.1 5.1 0 0 1 18 21H7Z'
        + 'm4.3-2h1.4v-4.61l1.65 1.65 1-1L12 11.7l-3.35 3.34 1 1 1.65-1.65V19Z';
    let tool, history, entry, favorite, title;
    let syncButton, syncStatus, syncJob, syncSummary;
    const cloudSync = () => window.__musicCloudSync;
    const cloudState = () => tool?.inited && tool.getStore();
    const account = state => !state?.host?.isAnonymous && validSongId(state?.host?.uid) ? String(state.host.uid) : '';
    let selectedCount = 0, selectionPayload = '';
    const batchPath = path + '/track/batch';
    const batchSelector = '[class*="BatchOperationHeaderWrapper_"] .btns';
    const validSongId = id => /^[1-9]\d{0,15}$/.test(id) && Number.isSafeInteger(Number(id));
    const batchButtons = new WeakMap();
    function renderSync() {
        const state = cloudState();
        const play = document.querySelector('[class*="UploadedTrackContainer_"] > button.play-all');
        if (!play) {
            syncButton?.remove();
            syncStatus?.remove();
            return;
        }
        if (!syncButton) {
            syncButton = document.createElement('button');
            syncButton.type = 'button';
            const content = document.createElement('span');
            content.className = 'cmd-button-content';
            content.textContent = '同步歌曲信息';
            syncButton.append(content);
            syncButton.title = '将匹配关系同步到网易云账号';
            syncButton.addEventListener('ncm-cloud-match-start', synchronizeCloud);
            syncStatus = document.createElement('p');
            syncStatus.className = 'ncm-cloud-sync-status';
            syncStatus.setAttribute('role', 'status');
            syncStatus.style.cssText = 'margin:8px 0;font-size:13px;color:var(--colorBlack4,currentColor)';
        }
        const classes = play.className.split(/\s+/).filter(name => name !== 'play-all' &&
            !name.startsWith('cmd-button-disabled') && !name.startsWith('cmd-button-with-icon'))
            .map(name => name.replace('surfacePri', 'surfaceSec').replace('surface-pri', 'surface-sec'));
        classes.push('ncm-cloud-sync');
        const className = classes.join(' ');
        if (syncButton.className !== className) syncButton.className = className;
        const style = play.style.cssText + ' width: auto; padding-inline: 12px; white-space: nowrap;';
        if (syncButton.style.cssText !== style) syncButton.style.cssText = style;
        const disabled = Boolean(syncJob || !cloudSync()?.available() || !account(state) ||
            state['async:cloudList']?.pageFetchLoading || !state['async:cloudList']?.cloudOnlineList?.length);
        if (syncButton.disabled !== disabled) syncButton.disabled = disabled;
        if (play.nextElementSibling !== syncButton) play.after(syncButton);
        const header = play.parentElement;
        if (header.previousElementSibling !== syncStatus) header.before(syncStatus);
        syncStatus.hidden = !syncSummary;
        if (syncStatus.textContent !== (syncSummary || '')) syncStatus.textContent = syncSummary || '';
    }

    async function synchronizeCloud() {
        const state = cloudState(), uid = account(state);
        const service = cloudSync();
        if (syncJob || !uid || !service?.available()) return;
        const items = state['async:cloudList']?.cloudOnlineList;
        if (!items?.length) return;
        const tracks = [...new Map(items.map(item => [String(item.songId), item])).values()];
        const currentAccount = () => account(cloudState()) === uid;
        syncJob = uid;
        const counts = {matched: 0, linked: 0, skipped: 0, failed: 0};
        try {
            for (const [index, track] of tracks.entries()) {
                if (!currentAccount()) {
                    syncSummary = '';
                    return;
                }
                syncSummary = `正在同步 ${index + 1}/${tracks.length} 首…`;
                renderSync();
                try {
                    const result = await service.synchronize(track, uid, currentAccount);
                    counts[result]++;
                } catch (_) {
                    counts.failed++;
                }
            }
            if (!currentAccount()) { syncSummary = ''; return; }
            const {matched, linked, skipped, failed} = counts;
            syncSummary = `同步完成 · 已写入网盘 ${matched} 首 · 已关联 ${linked} 首 · 未匹配 ${skipped} 首` +
                (failed ? ` · 请求失败 ${failed} 首` : '');
            if (matched) {
                try {
                    await tool.getDispatch()({type: 'async:cloudList/fetchList'});
                } catch (_) {
                    syncSummary += ' · 请重新打开网盘刷新列表';
                }
            }
        } finally {
            window.dispatchEvent(new Event('ncm-cloud-match-finish'));
            syncJob = null;
            renderSync();
        }
    }

    function mountBatch() {
        const page = history?.location.pathname;
        const cloud = page === batchPath;
        if (!cloud && !/^\/playlist\/batch\/[1-9]\d*\/?$/.test(page)) return;
        const group = document.querySelector(batchSelector);
        const buttons = [...group?.querySelectorAll('button') || []];
        const reference = buttons.find(button => button.textContent.trim() === '删除') ||
            buttons.find(button => button.textContent.trim() === '收藏');
        if (!reference) return;
        let download = batchButtons.get(reference);
        if (!download) {
            download = reference.cloneNode(true);
            download.removeAttribute('data-log');
            download.setAttribute('aria-label', '下载选中');
            download.style.width = 'auto';
            download.style.paddingInline = '12px';
            batchButtons.set(reference, download);
            const svg = download.querySelector('svg');
            const label = [...download.querySelectorAll('*')].find(node => node.childNodes.length === 1 &&
                node.firstChild.nodeType === 3 && node.textContent === reference.textContent);
            if (svg && label) {
                const arrow = document.createElementNS(svg.namespaceURI, 'path');
                arrow.setAttribute('d', 'M12 3v12m-5-5 5 5 5-5M5 20h14');
                arrow.setAttribute('stroke', 'currentColor');
                arrow.setAttribute('stroke-width', '1.8');
                arrow.setAttribute('fill', 'none');
                svg.replaceChildren(arrow);
                label.textContent = '下载选中';
            } else download.textContent = '下载选中';
        }
        const classes = reference.className + ' ncm-batch-download';
        if (download.className !== classes) download.className = classes;
        if (reference.nextElementSibling !== download) {
            group.querySelector('.ncm-batch-download')?.remove();
            reference.after(download);
        }
        const disabled = reference.disabled || !selectedCount;
        if (download.disabled !== disabled) download.disabled = disabled;
        const hint = disabled ? '请先勾选歌曲' : `下载选中的 ${selectedCount} 首${cloud ? '网盘原文件' : '歌曲'}`;
        if (download.title !== hint) download.title = hint;
        if (disabled) delete download.dataset.ncmBatchDownload;
        else {
            const action = (cloud ? 'cloud-batch:' : 'track-batch:') + selectionPayload;
            if (download.dataset.ncmBatchDownload !== action) download.dataset.ncmBatchDownload = action;
        }
    }

    // Use the site's selection callback; most selected rows are outside the visible table.
    const callbacks = new WeakMap();
    window.__musicBatchRuntime = runtime => {
        if (typeof runtime?.jsx !== 'function' || typeof runtime.jsxs !== 'function') return;
        return {...runtime, jsx(component, props, key) {
            const original = props?.onSelectChange;
            if (typeof original === 'function' && props.className === 'track-viewer' && Array.isArray(props.dataSource)) {
                if (!callbacks.has(original)) {
                    const page = history?.location.pathname;
                    callbacks.set(original, event => {
                        original(event);
                        if (!Array.isArray(event?.selected) || history?.location.pathname !== page) return;
                        const selected = event.selected.map(String).filter(validSongId);
                        selectedCount = selected.length;
                        selectionPayload = JSON.stringify(selected);
                        mountBatch();
                    });
                }
                props = {...props, onSelectChange: callbacks.get(original)};
            }
            return runtime.jsx(component, props, key);
        }};
    };

    function select() {
        if (!entry) return;
        const page = history.location.pathname;
        const active = page === path || page.startsWith(path + '/');
        entry.classList.toggle('selected', active);
        if (active) entry.setAttribute('aria-current', 'page');
        else entry.removeAttribute('aria-current');
        const text = entry.querySelector('.title');
        entry.firstElementChild.style.color = active ? 'var(--colorSidebar8)' : 'var(--colorBlack5)';
        if (text) text.style.color = active ? 'var(--colorSidebar8)' : 'var(--colorBlack3)';
    }

    function open() {
        if (!entry.hasAttribute('aria-current')) history.push(path);
    }

    function sync() {
        if (!history) {
            if (!tool.inited || typeof tool.getHistory !== 'function') return;
            const router = tool.getHistory();
            if (typeof router?.listen !== 'function') return;
            history = router;
            let page = router.location.pathname;
            history.listen(location => {
                if (location.pathname !== page) {
                    page = location.pathname;
                    selectedCount = 0;
                    selectionPayload = '';
                    mountBatch();
                }
                select();
            });
        }
        const anchor = document.getElementById('myFavorite');
        if (!anchor || document.getElementById('cloudDisk')) {
            entry?.remove();
            entry = favorite = title = null;
            return;
        }
        const siteTitle = anchor.querySelector('.title');
        if (anchor === favorite && siteTitle === title && anchor.nextElementSibling === entry) return;
        const item = anchor.cloneNode(true);
        const svg = item.querySelector('svg');
        if (!svg) return;

        item.id = 'ncm-music-cloud';
        item.classList.remove('focused', 'drop-disabled');
        item.removeAttribute('data-log');
        item.setAttribute('role', 'button');
        item.setAttribute('aria-label', label);
        item.title = label;
        item.tabIndex = 0;
        item.addEventListener('click', open);
        item.addEventListener('keydown', event => {
            if (event.key !== 'Enter' && event.key !== ' ') return;
            event.preventDefault();
            open();
        });
        const itemTitle = item.querySelector('.title');
        if (itemTitle) itemTitle.textContent = label;
        svg.parentElement.removeAttribute('aria-label');
        const shape = document.createElementNS(svg.namespaceURI, 'path');
        shape.setAttribute('d', iconPath);
        shape.setAttribute('fill', 'currentColor');
        shape.setAttribute('fill-rule', 'evenodd');
        svg.replaceChildren(shape);
        entry?.remove();
        [entry, favorite, title] = [item, anchor, siteTitle];
        select();
        anchor.after(entry);
    }

    window.__musicCloudAttach = siteTool => {
        tool = siteTool;
        delete window.__musicCloudAttach;
        window.addEventListener('ncm-cloud-uploaded', () => {
            if (history?.location.pathname.startsWith(path))
                tool.getDispatch()({type: 'async:cloudList/fetchList'});
        });
        new MutationObserver(() => { sync(); mountBatch(); renderSync(); }).observe(document, {subtree: true, childList: true,
            attributes: true, attributeFilter: ['disabled']});
        sync();
        renderSync();
    };
})();
