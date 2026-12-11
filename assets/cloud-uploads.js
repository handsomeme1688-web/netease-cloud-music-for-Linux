/* The chooser and account session stay in the native application. */
(() => {
    'use strict';
    const handler = window.webkit.messageHandlers.cloudUpload;
    const cloudMatch = window.webkit.messageHandlers.cloudMatch;
    let matching = false;
    window.addEventListener('ncm-cloud-match-write', event => {
        if (matching && typeof event.detail === 'string') cloudMatch.postMessage(event.detail);
    });
    window.addEventListener('ncm-cloud-match-finish', () => { matching = false; });
    const style = document.createElement('style');
    style.textContent = `
        .ncm-upload-toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
        .ncm-upload-toolbar button{width:auto!important;padding-inline:12px;white-space:nowrap}
        .ncm-upload-native-empty,.ncm-upload-local-toolbar > button:disabled,
        .ncm-upload-toolbar button[hidden]{display:none!important}
        .ncm-upload-queue{font-size:14px;color:var(--colorBlack3,currentColor)}
        .ncm-upload-queue header,.ncm-upload-row{display:grid;align-items:center;
            grid-template-columns:44px minmax(0,1.5fr) minmax(0,1fr)}
        .ncm-upload-queue header{min-height:38px;border-bottom:1px solid var(--colorBlack10,#8882);
            font-size:13px;color:var(--colorBlack5,#818895)}
        .ncm-upload-row{min-height:56px;border-radius:8px}
        .ncm-upload-row:nth-child(odd){background:var(--colorBlack11,#80808009)}
        .ncm-upload-row:hover{background:var(--colorBlack10,#80808016)}
        .ncm-upload-index{text-align:center;color:var(--colorBlack5,#818895);font-size:13px}
        .ncm-upload-name,.ncm-upload-format,.ncm-upload-phase{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
        .ncm-upload-format,.ncm-upload-phase{color:var(--colorBlack5,#818895);font-size:12px}
        .ncm-upload-title{min-width:0;padding-inline-end:12px}
        .ncm-upload-progress{display:grid;min-width:0;grid-template-columns:minmax(0,1fr) minmax(5em,auto);
            align-items:center;gap:8px;padding-inline-end:8px}
        .ncm-upload-progress progress{width:100%;min-width:0;height:4px;appearance:none;border:0;border-radius:4px;
            accent-color:#ff3654;background:var(--colorBlack9,#8884)}
        .ncm-upload-progress progress::-webkit-progress-bar{border-radius:4px;background:var(--colorBlack9,#8884)}
        .ncm-upload-progress progress::-webkit-progress-value{border-radius:4px;background:#ff3654}
        .ncm-upload-row[data-phase="failed"] .ncm-upload-phase{color:var(--colorSecondary2_1,#d93851)}
        .ncm-upload-summary{padding:8px 0;overflow-wrap:anywhere;color:var(--colorBlack5,#818895);font-size:13px}
        .ncm-upload-summary:empty{display:none}
        @media(max-width:860px){
            .ncm-upload-progress{grid-template-columns:minmax(0,1fr);gap:4px}
        }
    `;
    document.head.append(style);
    const headerSelector = '[class*="UploadedTrackContainer_"]';
    const selector = headerSelector + ' > button.play-all + button:not(.ncm-cloud-sync), ' +
        headerSelector + ' > .ncm-cloud-sync + button';
    const toolsSelector = '[class*="StyledHeader_s11xclzb"]';
    const viewerSelector = '[class*="UploadingTrackViewerCss_"]';
    const panel = document.createElement('section');
    panel.className = 'ncm-upload-queue';
    panel.setAttribute('aria-label', '上传队列');
    panel.innerHTML = '<header><span class="ncm-upload-index">#</span><span>标题</span><span>进度</span></header>' +
        '<div></div><p class="ncm-upload-summary" role="status"></p>';
    const [, list, summary] = panel.children;
    const toolbar = document.createElement('div');
    toolbar.className = 'ncm-upload-toolbar';
    toolbar.innerHTML = '<button type="button">上传本地音乐</button><button type="button" hidden></button>';
    const [choose, action] = toolbar.children;
    const rowTemplate = document.createElement('template');
    rowTemplate.innerHTML = '<div class="ncm-upload-row"><span class="ncm-upload-index"></span>' +
        '<div class="ncm-upload-title"><div class="ncm-upload-name"></div><div class="ncm-upload-format"></div></div>' +
        '<div class="ncm-upload-progress"><progress max="1"></progress><span class="ncm-upload-phase"></span></div></div>';
    const phaseLabels = {queued:'等待上传', checking:'正在检查', matching:'匹配歌曲信息',
        uploaded:'已上传', failed:'上传失败', cancelled:'已取消'};
    let job = null;
    let currentViewer, currentTools;

    function updateRow(index, item) {
        let row = list.children[index];
        if (!row) {
            row = rowTemplate.content.firstElementChild.cloneNode(true);
            row.firstElementChild.textContent = String(index + 1).padStart(2, '0');
            const [name, format] = row.children[1].children;
            name.textContent = name.title = item.name;
            format.textContent = item.format;
            row.querySelector('progress').setAttribute('aria-label', item.name + ' 上传进度');
            list.append(row);
        }
        row.dataset.phase = item.phase;
        const [progress, state] = row.lastElementChild.children;
        progress.value = item.fraction;
        state.textContent = item.phase === 'uploading' ? Math.round(100 * item.fraction) + '%' :
            phaseLabels[item.phase];
        state.title = item.detail || '';
    }

    function render() {
        const upload = document.querySelector(selector);
        if (upload && upload.title !== '上传本地音乐') {
            upload.title = '上传本地音乐';
            upload.setAttribute('aria-label', upload.title);
        }
        const viewer = document.querySelector(viewerSelector);
        const tools = document.querySelector(toolsSelector);
        if (viewer !== currentViewer) currentViewer?.classList.remove('ncm-upload-native-empty');
        if (tools !== currentTools) currentTools?.classList.remove('ncm-upload-local-toolbar');
        [currentViewer, currentTools] = [viewer, tools];
        const hasRows = Boolean(job?.rows.length);
        viewer?.classList.toggle('ncm-upload-native-empty', hasRows && Boolean(viewer.querySelector('.cmd-empty')));
        tools?.classList.toggle('ncm-upload-local-toolbar', Boolean(viewer?.querySelector('.cmd-empty')));
        if (tools) {
            const reference = tools.querySelector('button');
            const buttonClass = reference?.className.split(/\s+/).filter(name =>
                !name.startsWith('cmd-button-disabled') && !name.startsWith('cmd-button-with-icon')).join(' ') || '';
            for (const button of toolbar.children) {
                if (button.className !== buttonClass) button.className = buttonClass;
            }
            if (toolbar.parentNode !== tools) tools.append(toolbar);
        } else toolbar.remove();
        if (viewer && hasRows) {
            if (viewer.previousElementSibling !== panel) viewer.before(panel);
        } else panel.remove();
    }

    window.updateCloudUpload = (state, refresh, open) => {
        job = state;
        list.replaceChildren();
        state?.rows.forEach((row, index) => updateRow(index, row));
        summary.textContent = state?.message || '';
        choose.hidden = Boolean(state?.running);
        action.hidden = !state;
        action.disabled = Boolean(state?.cancelling);
        action.textContent = state?.cancelling ? '正在取消…' : state?.running ? '取消上传' : '清空记录';
        if (open) document.querySelector('a[href$="/cloudDisk/uploading"]')?.click();
        render();
        if (refresh) window.dispatchEvent(new Event('ncm-cloud-uploaded'));
    };
    window.updateCloudUploadRow = (index, row) => {
        if (!job?.rows[index]) return;
        job.rows[index] = row;
        updateRow(index, row);
    };
    document.addEventListener('click', event => {
        if (!event.isTrusted || !(event.target instanceof Element)) return;
        const sync = event.target.closest(headerSelector + ' > .ncm-cloud-sync:enabled');
        if (sync) {
            matching = true;
            event.preventDefault();
            event.stopPropagation();
            sync.dispatchEvent(new Event('ncm-cloud-match-start'));
            return;
        }
        const button = event.target.closest('button');
        const upload = button === choose || button?.matches(selector);
        if (!upload && button !== action) return;
        event.preventDefault();
        event.stopPropagation();
        if (job?.running) {
            if (!upload && !job.cancelling) handler.postMessage('cancel');
            if (upload) document.querySelector('a[href$="/cloudDisk/uploading"]')?.click();
        } else if (upload && !button.disabled) {
            handler.postMessage('choose');
        } else if (!upload) {
            handler.postMessage('clear');
        }
    }, true);
    new MutationObserver(render).observe(document.documentElement, {subtree: true, childList: true});
    handler.postMessage('read');
})();
