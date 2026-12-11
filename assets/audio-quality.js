/* Desktop quality controls, using the website's authenticated player actions. */
(() => {
    'use strict';
    if (location.origin !== 'https://music.163.com' ||
        location.pathname.replace(/\/$/, '') !== '/st/webplayer') return;
    const choices = [
        ['jymaster', 4999, '超清母带', '更丰富的录音细节', 'MASTER', 'SVIP'],
        ['jyeffect', 3999, '高清臻音', '增强声音细节与空间听感', '臻音', 'VIP'],
        ['hires', 1999, 'Hi-Res', '高解析度无损音质', 'Hi-Res', 'VIP'],
        ['lossless', 999, '无损', '高保真无损音质', 'SQ', 'VIP'],
        ['exhigh', 320, '极高', '最高 320 kbps', 'HQ', ''],
        ['higher', 192, '较高', '192 kbps', '♪', ''],
        ['standard', 128, '标准', '128 kbps', '♪', ''],
        ['vivid', 6999, '臻音全景声', '立体空间音频体验', 'VIVID', 'SVIP'],
        ['sky', 5999, '沉浸环绕声', '沉浸式空间听感', '环绕', 'SVIP']
    ].map(([level, value, name, description, icon, tier]) => ({level, value, name, description, icon, tier}));
    const find = value => choices.find(q => q.value === Number(value) || q.level === value);
    const audioTest = document.createElement('audio');
    const vividSupported = ['audio/av3a', 'audio/avs3', 'audio/mp4; codecs="av3a"']
        .some(type => audioTest.canPlayType(type));
    const nativeRequests = new Map();
    let requestId = 0;
    const nativeHandler = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.musicQuality;
    function takeNative(id) {
        const request = nativeRequests.get(id);
        if (!request) return null;
        nativeRequests.delete(id); clearTimeout(request.timer);
        if (request.signal) request.signal.removeEventListener('abort', request.cancel);
        return request;
    }
    Object.defineProperty(window, '__musicQualityResponse', {value: (id, data) => {
        const request = takeNative(id);
        if (!request) return;
        if (data) request.resolve(data); else request.reject(new Error('quality'));
    }});
    function requestNative(params, signal) {
        return new Promise((resolve, reject) => {
            if (signal && signal.aborted) { reject(new Error('cancelled')); return; }
            const input = Array.isArray(params.ids) ? params.ids : [params.ids];
            const ids = input.flatMap(value => typeof value === 'string' ? [].concat(JSON.parse(value)) : [value]).map(Number);
            const id = Date.now().toString(36) + '-' + (++requestId);
            const cancel = () => {
                if (!takeNative(id)) return;
                nativeHandler.postMessage(JSON.stringify({event: 'cancel', id})); reject(new Error('cancelled'));
            };
            const timer = setTimeout(cancel, 20000);
            nativeRequests.set(id, {resolve, reject, timer, signal, cancel});
            if (signal) signal.addEventListener('abort', cancel, {once: true});
            nativeHandler.postMessage(JSON.stringify({event: 'request', id, params: {ids,
                level: params.level, immerseType: params.immerseType}}));
        });
    }
    const metadata = new Map(), details = new Map(), patched = new WeakSet(), rows = new Map();
    const fingerprints = new Map();
    const sourceReplies = new Map();
    const sourceTypes = new Map();
    const sourceKey = url => String(url).replace(/^http:/, 'https:');
    const fingerprint = (url, hash, size) =>
        typeof hash === 'string' && /^[a-f0-9]{32}$/i.test(hash) && size > 0 ? hash.toLowerCase() + ':' + size : sourceKey(url);
    let preload, lookahead;
    const fields = {standard: 'l', higher: 'm', exhigh: 'h', lossless: 'sq', hires: 'hr',
        jyeffect: 'je', jymaster: 'jm', sky: 'sk', vivid: 'vi'};
    let tool, store, playerUrl, musicDetail, songQualities, pending, deferred, panel, list, footer, anchor, loading;
    let playback, bindingPlayback;
    let progressChannel, lyricProgress;
    const streamOwners = new WeakMap();
    let control, detailControl, settingRow, settingStatus;
    const settingChoices = new Map();
    const playerBarSelector = '#page_pc_mini_bar .right-side .right';
    let playerBars = [];
    let signature = '', scheduled = false, notice = '', lastTrack = '';
    const trackId = state => String(state.playing.resourceTrackId || '');
    const resourceId = state => String(state.playing.curPlaying?.resourceId || trackId(state));
    const currentHowl = () => window.__musicNativeHowl && window.__musicNativeHowl();
    const currentPosition = () => {
        const position = Number(currentHowl()?.seek());
        return Number.isFinite(position) ? Math.max(0, position) : 0;
    };
    function lyricControls(state) {
        const toggle = Boolean(resourceId(state));
        const radio = state.playing.playingMode === 'playFm';
        const queued = Boolean(state.playingList?.curPlayingList?.length);
        return {playing: state.playing.playingState === 2, toggle,
            previoustrack: radio ? toggle && state.fmPlaying?.currentIndex > 0 : queued,
            nexttrack: radio ? toggle : queued};
    }
    const lyricActions = new Map([['toggle', 'play_pause'], ['previoustrack', 'playprev'], ['nexttrack', 'playnext']]);
    Object.defineProperty(window, '__musicLyricControl', {value: action => {
        const type = lyricActions.get(action);
        if (type && store && lyricControls(store.getState())[action])
            store.dispatch({type: 'setting/handleDesktopLyricAction', payload: {type}});
    }});
    let officialLyrics;
    Object.defineProperty(window, '__musicCloudLyrics', {value: (id, signal) =>
        store && officialLyrics?.({songId: id, userId: store.getState().host.uid, lv: -1, kv: -1}, {signal})});
    Object.defineProperty(window, '__musicLyricPlayback', {value: () => {
        if (!store) return null;
        const state = store.getState(), playing = state.playing;
        const id = trackId(state) || String(playing.curPlaying?.track?.id || '');
        const howl = window.__musicStreamingActive?.();
        const owner = howl && streamOwners.get(howl) === resourceId(state);
        const progressId = String(lyricProgress?.playId || '');
        const matches = id && progressId && (progressId === String(playing.playId) ||
            progressId.split(/[_|]/, 1)[0] === id);
        const position = owner && howl._state === 'loaded' ? currentPosition() :
            matches ? lyricProgress.current : undefined;
        const track = playing.curPlaying?.track;
        return {id, kind: playing.resourceType, title: id ? (track?.name || playing.resourceTrackName || '') : '',
            cloud: Boolean(track?.privilege?.cloudSong && Number(track.songType) !== 0),
            stream: owner ? window.__musicStreamingId?.() : '',
            position: typeof position === 'string' && position.trim() ? Number(position) : position,
            advancing: playing.playingState === 2, controls: lyricControls(state)};
    }});
    Object.defineProperty(window, '__musicStreamType', {value: url => sourceTypes.get(sourceKey(url))});
    Object.defineProperty(window, '__musicStreamStartPosition', {value: url =>
        pending?.phase === 'switching' && pending.url === sourceKey(url) &&
        pending.track === trackId(store.getState()) ? pending.position : undefined});
    Object.defineProperty(window, '__musicStreamReplacement', {value: () => bindingPlayback?.replacement === true});
    const preference = state => {
        const quantity = state.setting.quantity || {};
        return find(state.host.isAnonymous ? quantity.listenAnon : quantity.listenReg) || find(quantity.listen);
    };
    const pauseAction = () => store.dispatch({type: 'playing/pause', payload: {}});
    Object.defineProperty(window, '__musicBindTrackPlayback', {value: (howl, source) => {
        const request = bindingPlayback;
        if (!request || request.source !== sourceKey(source)) return;
        request.howl = howl;
        const play = howl.play;
        howl.play = function () {
            if (request === playback && !request.paused) return play.apply(this, arguments);
            return null;
        };
    }});
    const remember = (state, choice) => store.dispatch({type: 'setting/updateQuantity', payload: {
        listen: choice.value, [state.host.isAnonymous ? 'listenAnon' : 'listenReg']: choice.value}});
    const emit = text => { notice = text; sync(); };
    function discardPreload(keepSource) {
        const url = keepSource && sourceKey(keepSource);
        const key = url && (fingerprints.get(url) || url);
        if (lookahead && (!key || lookahead.key !== key)) {
            lookahead.controller.abort();
            lookahead = null;
        }
        if (!preload) return;
        if (key === preload.key) return;
        const task = preload;
        preload = null;
        task.controller.abort();
        task.download.then(result => { if (result) result.release(); });
    }
    Object.defineProperty(window, '__musicDiscardPreload', {value: discardPreload});
    function upcomingTracks(state) {
        const mode = state.playing.playingMode;
        const list = state.playingList?.curPlayingList;
        if (!['playOrder', 'playCycle', 'playRandom'].includes(mode) || !list || list.length < 2) return [];
        const playing = resourceId(state);
        const current = list.find(entry => String(entry.resourceId) === playing);
        const order = mode === 'playRandom' ? 'randomOrder' : 'displayOrder';
        if (!current || !Number.isFinite(current[order])) return [];
        const ordered = list.filter(entry => entry !== current && Number.isFinite(entry[order]))
            .sort((a, b) => a[order] - b[order]);
        const after = ordered.filter(entry => entry[order] > current[order]);
        if (mode !== 'playOrder') after.push(...ordered.filter(entry => entry[order] <= current[order]));
        return after.slice(0, 3);
    }
    function prepareTransition(task, howl, url, info) {
        if (!store || !window.__musicPrepareTransition) return;
        const state = store.getState();
        const mode = state.playing.playingMode;
        const playing = resourceId(state), quality = preference(state);
        const song = String(info.songId);
        const isNext = snapshot => {
            const [item] = upcomingTracks(snapshot);
            return item && [item.trackId, item.track?.id, item.resourceId].some(id => String(id) === song);
        };
        if (state.playing.resourceIsTryType || !isNext(state)) return;
        task.reply = sourceReplies.get(url);
        window.__musicPrepareTransition(howl, url, Number(info.songDuration) / 1000, () => {
            const current = store.getState();
            if (preload !== task || currentHowl() !== howl || pending || resourceId(current) !== playing ||
                current.playing.playingMode !== mode || preference(current) !== quality || !isNext(current))
                return false;
            task.armed = true;
            return true;
        });
    }

    async function prefetchFurther(task, howl, firstSong) {
        if (!store || !playerUrl || lookahead) return;
        const connection = window.navigator?.connection;
        if (window.navigator?.onLine === false || connection?.saveData ||
            ['slow-2g', '2g', '3g'].includes(connection?.effectiveType)) return;
        const state = store.getState(), quality = preference(state), resource = resourceId(state);
        const getIds = snapshot => upcomingTracks(snapshot).slice(1)
            .filter(item => !item.resourceType || item.resourceType === 'track')
            .map(item => Number(item.trackId || item.track?.id || item.resourceId))
            .filter(id => Number.isSafeInteger(id) && id > 0 && id !== Number(firstSong));
        const ids = [...new Set(getIds(state))];
        if (!ids.length || !quality) return;
        const work = lookahead = {controller: new AbortController(), key: null};
        const valid = () => {
            const current = store.getState();
            return lookahead === work && preload === task && currentHowl() === howl &&
                howl.playing() && !howl._buffering && !pending && resourceId(current) === resource &&
                preference(current) === quality && ids.join(',') === [...new Set(getIds(current))].join(',');
        };
        const signal = work.controller.signal;
        try {
            if (!valid()) return;
            const response = await playerUrl({ids: ids.map(String), level: quality.level, encodeType: 'mp3',
                immerseType: 'ste', trialMode: -1}, {signal});
            for (const id of ids) {
                if (!valid()) break;
                const audio = response?.data?.find(item => Number(item.id) === id);
                if (audio?.code !== 200 || !audio.url || audio.freeTrialInfo || audio.type === 'av3a') continue;
                const url = sourceKey(audio.url);
                work.key = fingerprints.get(url) || url;
                const copy = await window.__musicFetchNativeAudio(url, signal, null, true);
                copy.release();
                if (!copy.persisted) break;
            }
        } catch (_) {
            // A slow link or foreground download ends this prefetch round.
        } finally {
            if (lookahead === work) lookahead = null;
        }
    }

    function preloadNext(info) {
        const howl = currentHowl(), url = sourceKey(info.musicurl);
        if (!howl || howl._state !== 'loaded' || !howl.playing() || pending ||
            !/^https:\/\/[^/]+\.music\.126\.net\//.test(url) || info.format === 'av3a' ||
            info.audioFormat === 'av3a' || (store && String(info.songId) === trackId(store.getState())) ||
            url === sourceKey([].concat(howl._src)[0])) return;
        const key = fingerprint(url, info.md5, info.fileSize);
        if (preload && preload.key === key) return;
        discardPreload();
        const task = preload = {key, controller: new AbortController(), bytes: 0, total: 0};
        task.download = window.__musicFetchNativeAudio(url, task.controller.signal, (bytes, total) => {
            task.bytes = bytes; task.total = total;
            if (task.progress) task.progress(bytes, total);
        }).catch(() => {
            if (preload === task) preload = null;
            return null;
        });
        if (!info.freeTrialInfo) prepareTransition(task, howl, url, info);
        task.download.then(copy => {
            if (copy?.persisted && preload === task) prefetchFurther(task, howl, info.songId);
        });
    }
    Object.defineProperty(window, '__musicTakePreload', {value: (url, signal, progress) => {
        const task = preload, key = sourceKey(url);
        if (!task) return null;
        if ((fingerprints.get(key) || key) !== task.key) { discardPreload(); return null; }
        preload = null;
        task.progress = progress;
        progress(task.bytes, task.total);
        const abort = () => task.controller.abort();
        signal.addEventListener('abort', abort, {once: true});
        return task.download.finally(() => signal.removeEventListener('abort', abort));
    }});
    function clearPending() {
        if (pending) {
            clearTimeout(pending.timer);
            if (pending.controller) pending.controller.abort();
            if (pending.prepared) pending.prepared.release();
        }
        pending = null;
    }
    function patchPlayback(audio) {
        const play = audio.play, pause = audio.pause, resume = audio.resumePlay;
        if (![play, pause, resume].every(method => typeof method === 'function')) return;
        audio.play = function (info) {
            const state = (store || tool?.app?._store)?.getState();
            const id = String(info.songId), source = sourceKey(info.musicurl);
            const paused = state?.playing.playingState === 1;
            const replacement = !paused && playback?.id !== id &&
                /^https:\/\/[^/]+\.music\.126\.net\//.test(source) &&
                !!window.__musicCanStreamSource?.(source, sourceTypes.get(source));
            const request = playback = {id, source, replacement, paused, resource: state ? resourceId(state) : ''};
            bindingPlayback = request;
            try {
                return Promise.resolve(play.apply(this, arguments)).then(result => {
                    // The site publishes Playing when its load promise resolves.
                    request.restorePause = request.howl && request.paused;
                    return result;
                });
            } finally {
                bindingPlayback = null;
            }
        };
        audio.pause = function (info) {
            const howl = playback?.howl;
            if (!howl) return pause.apply(this, arguments);
            playback.paused = true;
            // A queued pause on an unstarted Web Audio track would stop its first explicit resume.
            if (howl._state === 'loading' && howl._webAudio) return Promise.resolve(true);
            return pause.call(this, {...info, playId: playback.id});
        };
        audio.resumePlay = function (info) {
            if (!playback?.howl || !playback.paused) return resume.apply(this, arguments);
            playback.paused = playback.restorePause = false;
            // A pending load already has a callback that will start playback.
            if (playback.howl._state === 'loading') return Promise.resolve(true);
            return resume.call(this, {...info, playId: playback.id});
        };
    }
    function patchExports(module, source, overrides) {
        const exports = module.exports;
        if (source.includes('namespace:"playing"') && Array.isArray(exports.default)) {
            const model = exports.default.find(entry => entry?.[1] === 'playing');
            if (typeof model?.[0] === 'function') {
                const create = model[0];
                model[0] = async function () {
                    const playing = await create.apply(this, arguments);
                    const setPlaying = playing?.effects?.setPlaying;
                    if (typeof setPlaying !== 'function') return playing;
                    playing.effects.setPlaying = function (action) {
                        const next = action.payload?.trackIn?.resourceId;
                        if (store && next && String(next) !== resourceId(store.getState()) &&
                            action.payload.playingState === 2 && action.payload.fromType === 'call') {
                            window.__musicStreamSwitch?.();
                        }
                        return setPlaying.apply(this, arguments);
                    };
                    return playing;
                };
            }
        }
        // The web player renders an empty error as a red cross with no message.
        if (source.includes('cmd-toast-wrapper') && typeof exports.L?.create === 'function') {
            const toast = exports.L, create = toast.create;
            toast.create = function (options) {
                const content = options?.content;
                if (options?.type === 'error' && !options.icon &&
                    (content == null || content === false || typeof content === 'string' && !content.trim())) {
                    window.webkit?.messageHandlers?.playbackRecovery?.postMessage('{"event":"empty-error-toast"}');
                    return;
                }
                return create.apply(this, arguments);
            };
            return;
        }
        if (isProgressModule(source) && exports !== progressChannel &&
            exports.b?.getValue && exports.c?.getValue && exports.d?.next) {
            progressChannel = exports;
            lyricProgress = undefined;
            exports.d.subscribe?.(frame => { if (progressChannel === exports) lyricProgress = frame; });
        }
        if (source.includes('getCacheProgressPercent()') && exports.AudioPlayer &&
            typeof exports.AudioPlayer.preLoad === 'function') {
            const audio = exports.AudioPlayer, original = audio.preLoad;
            patchPlayback(audio);
            audio.preLoad = function (info) {
                if (info && window.__musicFetchNativeAudio) preloadNext(info);
                return original.apply(this, arguments);
            };
        }
        for (const value of Object.values(exports)) {
            if (!value) continue;
            if (typeof value.getDispatch === 'function' && typeof value.getStore === 'function') {
                tool = value;
                window.__musicCloudAttach?.(value);
            }
            if (value instanceof Map) {
                if (value.get('jymaster') === 4999000) value.set('vivid', 6999000);
                if (value.get(4999000) === 'jymaster') value.set(6999000, 'vivid');
                if (value.get(4999000) === '超清母带') value.set(6999000, '臻音全景声');
            } else if (value[4999] && value[4999].serverUsedId === 'jymaster') {
                value[6999] = {type: 'envSound', vipType: 'svip', bitRate: 6999,
                    label: '臻音全景声', tagName: '臻音全景声', serverUsedId: 'vivid'};
            } else if (value[4999] === 'jymaster') value[6999] = 'vivid';
        }
        if (source.includes('serverUsedId:"jymaster"') && typeof exports.d === 'function') songQualities = exports.d;
        for (const key of Object.keys(exports)) {
            const fn = exports[key];
            if (typeof fn === 'function' && fn.toString().includes('.quality') && fn.toString().includes('"jymaster"'))
                overrides[key] = (choice, track) => (find(choice.quality) || {}).level || fn(choice, track);
        }
        if (source.includes('/api/song/enhance/player/url/v1') && typeof exports.Of === 'function') {
            const request = exports.Of;
            musicDetail = exports.Sf;
            officialLyrics = exports.T;
            if (source.includes('/api/cloudsearch/pc') && source.includes('/api/v3/song/detail'))
                window.__musicCloudCatalogConnect?.(exports.V, exports.Yg);
            async function fetchSource(params, options) {
                const high = ['lossless', 'hires', 'jyeffect', 'jymaster', 'sky'].includes(params.level);
                const signal = options?.signal;
                let response;
                if (nativeHandler) {
                    try {
                        response = await requestNative(params, signal);
                    } catch (error) {
                        if (signal?.aborted) throw error;
                    }
                }
                if (response?.code !== 200 || !response.data?.some(item => item.url))
                    response = await request({...params,
                        encodeType: params.level === 'vivid' ? 'mp3' : high ? 'flac' : params.encodeType}, options);
                return response;
            }
            playerUrl = overrides.Of = async (params, options) => {
                const input = Array.isArray(params.ids) ? params.ids : [params.ids];
                const ids = input.flatMap(value => typeof value === 'string' ? [].concat(JSON.parse(value)) : [value]).map(String);
                if (pending && pending.phase === 'switching' && pending.reply &&
                    ids.length === 1 && ids[0] === pending.track && params.level === pending.actual.level) return pending.reply;
                const prefetched = preload?.armed && preload.reply;
                if (prefetched && ids.length === 1 && ids[0] === prefetched.song &&
                    params.level === prefetched.level && Date.now() < prefetched.expires) return prefetched.response;
                const response = await fetchSource(params, options);
                for (const item of response && response.data || []) {
                    if (item.url) {
                        const url = sourceKey(item.url);
                        fingerprints.set(url, fingerprint(url, item.md5, item.size));
                        sourceTypes.set(url, item.type);
                        if (item.code === 200 && !item.freeTrialInfo && Number(item.expi) > 10) {
                            sourceReplies.set(url, {song: String(item.id), level: params.level,
                                expires: Date.now() + (Math.min(Number(item.expi), 600) - 5) * 1000,
                                response: {...response, data: [item]}});
                        }
                    }
                    const choice = find(item.level);
                    if (!choice || !item.id) continue;
                    metadata.set(String(item.id) + ':' + choice.value, {bitrate: Number(item.br) || 0});
                }
                while (metadata.size > 24) metadata.delete(metadata.keys().next().value);
                while (fingerprints.size > 24) fingerprints.delete(fingerprints.keys().next().value);
                while (sourceTypes.size > 24) sourceTypes.delete(sourceTypes.keys().next().value);
                while (sourceReplies.size > 16) sourceReplies.delete(sourceReplies.keys().next().value);
                return response;
            };
        }
        for (const key of Object.keys(overrides)) {
            if ((Object.getOwnPropertyDescriptor(exports, key) || {}).writable) exports[key] = overrides[key];
        }
    }
    const isProgressModule = source => source.includes('inSeek:!1') && source.includes('.asObservable()');
    function inspect(chunk) {
        const factories = chunk && chunk[1];
        if (!factories) return;
        for (const key of Object.keys(factories)) {
            const factory = factories[key];
            if (typeof factory !== 'function' || patched.has(factory)) continue;
            const source = factory.toString();
            const batch = source.includes('onSelectChange') && source.includes('className:"track-viewer"') &&
                (source.includes('/playlist/batch/') || source.includes('/cloudDisk/track/batch'));
            if (!source.includes('this.app._store.dispatch') && !source.includes('serverUsedId:"jymaster"') &&
                !source.includes('namespace:"playing"') &&
                !source.includes('cmd-toast-wrapper') &&
                !source.includes('[[5999e3,"sky"]') && !source.includes('5999:"sky"') &&
                !source.includes('/api/song/enhance/player/url/v1') && !source.includes('getCacheProgressPercent()') &&
                !isProgressModule(source) && !batch) continue;
            const wrapped = function (module, exports, require) {
                const overrides = {};
                const adapted = new Proxy(require, {
                    apply(target, self, args) {
                        const value = Reflect.apply(target, self, args);
                        return batch ? window.__musicBatchRuntime?.(value) || value : value;
                    },
                    get: (target, key) => key === 'd' ?
                        (output, name, getter) => target.d(output, name, () => overrides[name] || getter()) : Reflect.get(target, key)
                });
                factory.call(this, module, exports, adapted);
                patchExports(module, source, overrides);
            };
            patched.add(wrapped);
            factories[key] = wrapped;
        }
    }
    const chunks = window.webpackJsonp = window.webpackJsonp || [];
    const wrapPush = push => function (chunk) { inspect(chunk); return push.apply(this, arguments); };
    let push = wrapPush(chunks.push);
    Object.defineProperty(chunks, 'push', {configurable: true, get: () => push,
        set: next => { push = wrapPush(next); }});
    for (const chunk of chunks) inspect(chunk);

    function fetchDetails() {
        const id = trackId(store.getState());
        if (!id || !musicDetail || details.has(id) && details.get(id) !== false) return;
        details.set(id, null);
        musicDetail({songId: Number(id)}).then(response => {
            details.set(id, response && response.data || false);
            while (details.size > 24) details.delete(details.keys().next().value);
            sync();
        }).catch(() => { details.set(id, false); sync(); });
    }

    function originalQuality(playing) {
        const track = playing.curPlaying && playing.curPlaying.track;
        return playing.curPlaying && (playing.trackFileType === 'local' ||
            track?.privilege?.cloudSong || /voice/i.test(playing.resourceType || ''));
    }

    function restriction(choice, state) {
        const host = state.host || {}, playing = state.playing;
        const track = playing.curPlaying && playing.curPlaying.track;
        const maxFree = Math.max(192, Number((playing.resourcePrivilege || {}).maxFreeBr) || 0);
        const purchased = !!(track && track.privilege && track.privilege.payed);
        const musicPackage = host.isMusicPackage && (state.configCenter || {})['preload#musicPackageCanUseHiresAndLoseless'];
        const trial = (host.soundQualityUseRightInfoMap || {})[choice.level];
        const allowed = host.isPlusVip || host.isVinylVip && choice.tier !== 'SVIP' || choice.value <= maxFree ||
            purchased || musicPackage && [320, 999, 1999].includes(choice.value) || trial && trial.canUse;
        if (!allowed) return host.isAnonymous ? '登录后查看可用音质' : choice.tier === 'SVIP' ? '需超级会员' : '需黑胶会员';
        if (choice.level === 'vivid' && !vividSupported) return '需 AV3A 解码支持';
        return '';
    }

    function songAvailability(choice, state) {
        const id = trackId(state);
        if (!id) return '';
        const playing = state.playing, track = playing.curPlaying && playing.curPlaying.track;
        if (originalQuality(playing)) return '当前内容使用原始音质';
        const detail = details.get(id);
        if (detail) {
            const audio = detail[fields[choice.level]];
            const exists = audio && Number(audio.size) > 0 || choice.level === 'sky' &&
                Array.isArray(detail.sks) && detail.sks.some(item => Number(item.size) > 0);
            return exists ? '' : '当前歌曲暂无该音质';
        }
        if (detail === null) return '正在查询歌曲音质';
        if (track && songQualities && choice.level !== 'vivid' && !songQualities(track).includes(choice.value))
            return '当前歌曲暂无该音质';
        return '';
    }
    function prepareQuality(ticket, audio) {
        const stream = window.__musicCanStreamSource?.(audio.url, audio.type);
        const duration = Number(audio.time) / 1000;
        let last = -1;
        return new Promise((resolve, reject) => {
            window.__musicFetchNativeAudio(audio.url, ticket.controller.signal, (bytes, total) => {
                if (pending !== ticket || ticket.phase !== 'buffering' || total <= 0) return;
                const percent = Math.min(99, Math.floor(bytes * 100 / total));
                if (percent !== last) { last = percent; emit('正在加载' + ticket.actual.name + ' · ' + percent + '%'); }
                if (!stream) return;
                const position = currentPosition();
                const seconds = duration > 0 ? duration : currentHowl()?.duration?.();
                // Keep the old source playing until the new one can resume near its clock.
                const required = seconds > 0 ? total * Math.min(1, (position + 3) / seconds) :
                    position > 0 ? total : 0;
                if (bytes >= Math.min(total, Math.max(64 * 1024, required))) resolve();
            }).then(copy => {
                if (pending === ticket) ticket.prepared = copy;
                else copy.release();
                resolve();
            }, reject);
        });
    }

    async function choose(choice) {
        if (!store || pending || restriction(choice, store.getState())) return;
        const state = store.getState(), id = trackId(state);
        deferred = null;
        if (preference(state) !== choice) {
            discardPreload();
            remember(state, choice);
        }
        if (!id) { emit('已设置默认音质'); return; }
        if (originalQuality(state.playing)) { emit('默认音质已保存，当前内容使用原始音质'); return; }
        const howl = currentHowl();
        if (howl && howl._state === 'loading') {
            const selection = deferred = {id, choice};
            howl.once('load', () => setTimeout(() => {
                const current = store.getState();
                if (deferred === selection && currentHowl() === howl && trackId(current) === id &&
                    preference(current) === choice) choose(choice);
            }, 0));
            emit('默认音质已保存，歌曲加载后应用');
            return;
        }
        if (howl && howl._state === 'loaded' && Number(state.playing.resourcePlayingQuality) === choice.value) {
            emit('已使用' + choice.name);
            return;
        }
        const ticket = pending = {track: id, choice, phase: 'checking', controller: new AbortController(),
            paused: howl ? !howl.playing() : state.playing.playingState !== 2};
        ticket.timer = setTimeout(() => {
            if (pending === ticket) { clearPending(); emit('切换超时，请重试'); }
        }, 930000);
        emit('正在获取' + choice.name + '…');
        let checkTimer;
        try {
            const response = await Promise.race([
                playerUrl({ids: [JSON.stringify(Number(id))], level: choice.level,
                    encodeType: 'mp3', immerseType: 'ste', trialMode: -1}, {
                    skipLocalRpcCache: true, signal: ticket.controller.signal}),
                new Promise((_, reject) => { checkTimer = setTimeout(() => reject(new Error('timeout')), 15000); })
            ]);
            if (pending !== ticket || trackId(store.getState()) !== id) return;
            const audio = response && response.data && response.data.find(item => String(item.id) === id);
            const actual = audio && find(audio.level);
            if (!audio || !audio.url || !actual || audio.freeTrialInfo) throw new Error('unavailable');
            if (audio.type === 'av3a' && !vividSupported) throw new Error('codec');
            if (response.cacheLimit && audio.size > response.cacheLimit) throw new Error('size');
            if (actual.value === Number(store.getState().playing.resourcePlayingQuality)) {
                clearPending(); emit(actual.value === choice.value ? '已使用' + actual.name : '当前歌曲使用' + actual.name);
                return;
            }
            Object.assign(ticket, {actual, reply: response, url: sourceKey(audio.url)});
            if (window.__musicFetchNativeAudio) {
                discardPreload();
                ticket.phase = 'buffering';
                await prepareQuality(ticket, audio);
            }
            if (pending !== ticket || trackId(store.getState()) !== id) return;
            const active = currentHowl();
            ticket.position = active?._state === 'loaded' ? currentPosition() : 0;
            ticket.paused = active ? !active.playing() : store.getState().playing.playingState !== 2;
            ticket.phase = 'switching';
            ticket.awaiting = true;
            emit('正在切换至' + actual.name + '…');
            const result = store.dispatch({type: 'playing/switchQuality', payload: {quality: {
                quality: actual.value, type: ['sky', 'vivid'].includes(actual.level) ? 'envSound' : 'soundQuality'},
                current: ticket.position, triggerScene: 'miniBar'}});
            if (result && typeof result.then === 'function') { await result; ticket.finished = true; }
            ticket.awaiting = false; sync();
        } catch (error) {
            if (pending === ticket) {
                clearPending(); emit(error.message === 'size' ? '该音质文件较大，请选择其他档位' :
                    error.message === 'codec' ? '当前播放引擎需要 AV3A 解码支持' :
                    error.message === 'unavailable' ? '当前账号或歌曲暂未提供' + choice.name : '音质加载失败，请重试或选择其他档位');
            }
        } finally { clearTimeout(checkTimer); }
    }
    function element(tag, className, text) {
        const node = document.createElement(tag);
        node.className = className;
        if (text) node.textContent = text;
        return node;
    }
    function close() {
        if (!panel) return;
        panel.hidden = true;
        if (anchor) anchor.setAttribute('aria-expanded', 'false');
    }
    function visible(node) {
        const rect = node.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0 && rect.top < innerHeight && rect.bottom > 0 &&
            getComputedStyle(node).visibility !== 'hidden';
    }
    function position() {
        if (!anchor || panel.hidden) return;
        if (!visible(anchor)) { close(); return; }
        const rect = anchor.getBoundingClientRect(), width = Math.min(356, innerWidth - 24);
        const above = rect.top - 24, below = innerHeight - rect.bottom - 24;
        const openAbove = above >= below;
        const fitsBeside = Math.max(above, below) >= 180;
        panel.style.width = width + 'px';
        const left = rect.right - width;
        panel.style.left = Math.max(12, Math.min(left, innerWidth - width - 12)) + 'px';
        panel.style.maxHeight = (fitsBeside ? Math.max(above, below) : innerHeight - 24) + 'px';
        panel.style.top = fitsBeside ? (openAbove ? 'auto' : (rect.bottom + 12) + 'px') : '12px';
        panel.style.bottom = fitsBeside && openAbove ? (innerHeight - rect.top + 12) + 'px' : 'auto';
    }
    function open(button) {
        if (anchor === button && !panel.hidden) { close(); return; }
        close(); anchor = button; panel.hidden = false; fetchDetails();
        button.setAttribute('aria-expanded', 'true');
        const computed = getComputedStyle(button);
        const colors = (computed.getPropertyValue('--q-control-fg') || computed.color).match(/\d+/g) || [];
        panel.dataset.theme = colors.slice(0, 3).reduce((sum, n) => sum + Number(n), 0) > 480 ? 'dark' : 'light';
        sync(); position();
        const selected = list.querySelector('[aria-checked="true"]:not(:disabled)') || list.querySelector('button:not(:disabled)');
        if (selected) selected.focus();
    }
    function sync() {
        if (!store || !panel) return;
        window.__musicDesktopLyrics?.refresh();
        const state = store.getState(), playing = state.playing, id = trackId(state);
        const resource = resourceId(state);
        if (playback?.restorePause && resource === playback.resource &&
            String(playing.playId) === playback.id && playing.playingState === 2) {
            const request = playback;
            request.restorePause = false;
            Promise.resolve().then(() => {
                if (request === playback && request.paused && resourceId(store.getState()) === resource) pauseAction();
            });
        }
        const oldSeek = lastTrack && resource && lastTrack !== resource && playing.loadingSeekDuration;
        if (lastTrack !== resource) {
            lastTrack = resource;
            deferred = null;
            loading = null;
            notice = '';
            if (!panel.hidden) fetchDetails();
        }
        let interruptedQualitySwitch = false;
        if (pending && pending.track !== id) {
            interruptedQualitySwitch = pending.phase === 'switching';
            clearPending(); notice = '';
        }
        if (oldSeek || interruptedQualitySwitch) {
            const restore = playing.restoreResource;
            const restoring = restore && (String(restore.id) === resource || id && String(restore.trackId) === id);
            if (!restoring) store.dispatch({type: 'playing/onLoadingSeekUpdate', payload: {loadingSeekDuration: 0}});
        }
        if (pending && pending.phase === 'switching' && !pending.awaiting &&
            (pending.finished || Number(playing.resourcePlayingQuality) === pending.actual.value)) {
            const howl = currentHowl();
            if (howl && howl._state === 'loaded') {
                const ticket = pending; clearPending();
                notice = Number(playing.resourcePlayingQuality) === ticket.choice.value ? '已切换至' + ticket.choice.name :
                    '当前歌曲提供' + (find(playing.resourcePlayingQuality) || ticket.actual).name;
                if (ticket.paused) pauseAction();
            }
        }
        const actual = find(playing.resourcePlayingQuality);
        const preferred = preference(state);
        const blocked = choices.map(q => restriction(q, state));
        const reasons = choices.map((q, i) => blocked[i] || songAvailability(q, state));
        const next = [id, actual && actual.value, preferred && preferred.value, notice,
            !!pending, loading && loading.label, blocked.join(','), reasons.join(',')].join('|');
        if (next === signature) return;
        signature = next;
        const label = loading ? loading.label : pending ? '切换中…' : actual && id ? actual.name : '音质';
        for (const button of [control, detailControl]) {
            if (button.textContent !== label) button.textContent = label;
            button.title = loading ? '正在加载音频' : actual && id ? '当前音质：' + actual.name : '选择播放音质';
        }
        if (settingStatus.textContent !== notice) settingStatus.textContent = notice;
        choices.forEach((choice, index) => {
            const row = rows.get(choice.value), reason = reasons[index];
            row.disabled = !!pending || !!blocked[index];
            row.title = reason || choice.description;
            row.setAttribute('aria-checked', String(preferred === choice));
            row.querySelector('.ncm-quality-description').textContent = reason || choice.description;
            const radio = settingChoices.get(choice.value);
            radio.checked = preferred === choice;
            radio.disabled = row.disabled;
            radio.parentNode.title = blocked[index];
        });
        const info = actual && metadata.get(id + ':' + actual.value);
        const current = id && actual ? '当前播放：' + actual.name +
            (info && info.bitrate ? ' · ' + Math.round(info.bitrate / 1000) + ' kbps' : '') : '';
        footer.textContent = [preferred && '默认：' + preferred.name, current, notice].filter(Boolean).join(' · ');
    }
    function placeBadge(button, bar) {
        if (button.hidden !== !bar) button.hidden = !bar;
        if (!bar) return;
        if (button.parentNode !== bar) bar.insertBefore(button, bar.firstChild);
        const icon = button === detailControl && bar.querySelector('svg');
        button.style.setProperty('--q-control-fg', getComputedStyle(icon || bar).color);
    }
    function place() {
        scheduled = false;
        playerBars = [...document.querySelectorAll(playerBarSelector)];
        const details = playerBars.filter(bar => bar.closest('.vinyl-page-bar-wrapper'));
        const minis = playerBars.filter(bar => !details.includes(bar));
        placeBadge(control, minis.find(visible) || minis[0]);
        placeBadge(detailControl, details.find(visible) || details[0]);
        const settings = document.querySelector('#page_pc_setting #play > .play');
        if (settings && settingRow.parentNode !== settings) settings.insertBefore(settingRow, settings.firstChild);
        sync();
        position();
    }
    function makeControl(kind, label) {
        const button = element('button', 'ncm-quality-button ncm-quality-' + kind, '音质');
        button.type = 'button';
        button.setAttribute('aria-label', label);
        button.setAttribute('aria-haspopup', 'menu');
        button.setAttribute('aria-expanded', 'false');
        button.addEventListener('click', event => { event.stopPropagation(); open(button); });
        return button;
    }
    function makeQualitySettings() {
        const row = element('section', 'ncm-quality-setting-row');
        const label = element('span', 'ncm-quality-setting-label', '默认音质');
        label.id = 'ncm-default-quality-label';
        const content = element('div', 'ncm-quality-setting-content');
        const options = element('div', 'ncm-quality-setting-options');
        options.setAttribute('role', 'radiogroup');
        options.setAttribute('aria-labelledby', label.id);
        for (const choice of [...choices].sort((a, b) => a.value - b.value)) {
            const option = element('label', 'ncm-quality-setting-option');
            const radio = element('input', 'ncm-quality-setting-radio');
            radio.type = 'radio';
            radio.name = 'ncm-default-quality';
            radio.value = String(choice.value);
            radio.addEventListener('change', () => { if (radio.checked) choose(choice); });
            settingChoices.set(choice.value, radio);
            option.appendChild(radio);
            option.appendChild(element('span', '', choice.name));
            options.appendChild(option);
        }
        settingStatus = element('div', 'ncm-quality-setting-status');
        settingStatus.setAttribute('role', 'status');
        content.appendChild(options);
        content.appendChild(settingStatus);
        row.appendChild(label);
        row.appendChild(content);
        return row;
    }
    function publishClock({detail: {howl, position, duration, cacheProgress}}) {
        if (!progressChannel || howl !== currentHowl() || progressChannel.c.getValue()?.inSeek) return;
        const state = store.getState(), id = trackId(state);
        if (!id || streamOwners.get(howl) !== resourceId(state)) return;
        if (!state.playing.resourceDuration && !state.playing.resourceIsTryType && Number.isFinite(duration) && duration > 0) {
            store.dispatch({type: 'playing/onUpdate', payload: {resourceDuration: Math.max(1, Math.floor(duration))}});
        }
        // The site's seek gate can outlive the stream that opened it.
        // This tick comes from the playing stream and has no pending seek.
        if (progressChannel.b.getValue()) progressChannel.b.next(false);
        const playId = String(state.playing.playId || '');
        progressChannel.d.next({playId: playId.split('_')[0] === id ? playId : id,
            current: position, cacheProgress, force: false});
    }
    function mount() {
        if (!tool || !tool.app || !tool.app._store || !playerUrl || !document.body) return false;
        store = tool.app._store;
        if (!store.getState().playing || !store.getState().setting) return false;
        const style = element('style', ''); style.textContent = STYLE; document.head.appendChild(style);
        control = makeControl('mini', '选择播放音质');
        detailControl = makeControl('detail', '歌曲详情页播放音质');
        settingRow = makeQualitySettings();
        document.body.appendChild(control);
        document.body.appendChild(detailControl);
        panel = element('div', 'ncm-quality-panel'); panel.hidden = true;
        panel.setAttribute('role', 'menu'); panel.setAttribute('aria-label', '默认音质');
        const header = element('div', 'ncm-quality-header', '默认音质');
        const dismiss = element('button', 'ncm-quality-close', '×'); dismiss.type = 'button';
        dismiss.setAttribute('aria-label', '关闭音质菜单'); dismiss.addEventListener('click', close); header.appendChild(dismiss);
        list = element('div', 'ncm-quality-list'); footer = element('div', 'ncm-quality-footer');
        footer.setAttribute('aria-live', 'polite');
        choices.forEach((choice, index) => {
            if (!index || index === 7) list.appendChild(element('div', 'ncm-quality-group', index ? '空间音频' : '音质'));
            const row = element('button', 'ncm-quality-row'); row.type = 'button';
            row.setAttribute('role', 'menuitemradio'); row.dataset.level = choice.level;
            const icon = element('span', 'ncm-quality-icon', choice.icon);
            const text = element('span', 'ncm-quality-text');
            const name = element('span', 'ncm-quality-name', choice.name);
            if (choice.tier) name.appendChild(element('span', 'ncm-quality-tier', choice.tier));
            text.appendChild(name); text.appendChild(element('span', 'ncm-quality-description', choice.description));
            row.appendChild(icon); row.appendChild(text); row.appendChild(element('span', 'ncm-quality-check', '✓'));
            row.addEventListener('click', () => choose(choice)); rows.set(choice.value, row); list.appendChild(row);
        });
        panel.appendChild(header); panel.appendChild(list); panel.appendChild(footer); document.body.appendChild(panel);
        panel.addEventListener('keydown', event => {
            if (event.key === 'Escape') { close(); if (anchor) anchor.focus(); event.preventDefault(); return; }
            if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
            const buttons = [...list.querySelectorAll('button:not(:disabled)')];
            if (!buttons.length) return;
            const index = buttons.indexOf(document.activeElement);
            const next = event.key === 'Home' ? 0 : event.key === 'End' ? buttons.length - 1 :
                (index + (event.key === 'ArrowUp' ? -1 : 1) + buttons.length) % buttons.length;
            buttons[next].focus(); event.preventDefault();
        });
        document.addEventListener('pointerdown', event => {
            if (!panel.hidden && !panel.contains(event.target) && event.target !== anchor) close();
        }, true);
        window.addEventListener('resize', place);
        window.addEventListener('scroll', position, true);
        window.addEventListener('music-audio-stream-open', ({detail: howl}) => {
            streamOwners.set(howl, resourceId(store.getState()));
            window.__musicDesktopLyrics?.refresh();
        });
        window.addEventListener('music-audio-clock', publishClock);
        window.addEventListener('music-audio-progress', ({detail}) => {
            if (detail.loading) {
                const percent = detail.total ? Math.min(99, Math.floor(detail.bytes * 100 / detail.total)) : null;
                loading = {howl: detail.howl, label: detail.decoding ? '解码中…' :
                    percent === null ? '加载中…' : '加载 ' + percent + '%'};
            } else if (loading && loading.howl === detail.howl) {
                loading = null;
            }
            sync();
        });
        window.addEventListener('music-audio-ready', ({detail: howl}) => setTimeout(() => {
            if (howl === currentHowl() && howl.playing() && !pending)
                store.dispatch({type: 'playing/preFetchNext', payload: {}});
        }, 1000));
        window.addEventListener('music-audio-load-error', event => {
            if (pending && pending.phase === 'switching' && event.detail === currentHowl()) {
                clearPending(); emit('音质加载失败，请重试或选择其他档位');
            }
        });
        const containsBar = node => playerBars.some(bar => node.contains(bar));
        const schedulePlacement = () => {
            if (!scheduled) { scheduled = true; requestAnimationFrame(place); }
        };
        const addsBar = node => node.nodeType === 1 &&
            (node.matches(playerBarSelector) || node.querySelector(playerBarSelector));
        const observer = new MutationObserver(records => {
            if (playerBars.some(bar => !bar.isConnected) ||
                records.some(record => [...record.addedNodes].some(addsBar))) {
                place();
            } else if (records.some(record => record.type === 'childList' || containsBar(record.target))) {
                schedulePlacement();
            }
        });
        observer.observe(document.body, {childList: true, subtree: true, attributes: true,
            attributeFilter: ['class', 'style', 'hidden']});
        for (const type of ['transitionend', 'transitioncancel', 'animationend', 'animationcancel']) {
            document.addEventListener(type, event => {
                if (containsBar(event.target)) schedulePlacement();
            }, true);
        }
        store.subscribe(sync); place();
        window.addEventListener('pageshow', place);
        window.addEventListener('pagehide', () => { clearPending(); discardPreload(); });
        return true;
    }
    const STYLE = `
.ncm-quality-button{position:fixed;z-index:1000;font:inherit;font-size:11px;line-height:20px;white-space:nowrap;color:var(--q-control-fg,inherit);background:transparent;border:1px solid currentColor;border-radius:4px;padding:0 7px;opacity:.75;cursor:pointer}
.ncm-quality-button[hidden]{display:none}
.ncm-quality-mini,.ncm-quality-detail{position:static;flex:none}
.ncm-quality-detail{opacity:1}
.ncm-quality-setting-row{display:grid;grid-template-columns:var(--music-setting-label-width,7em) minmax(0,1fr);
    align-items:start;column-gap:8px;font-size:var(--music-setting-font-size,13px);line-height:var(--music-setting-line-height,20px)}
.ncm-quality-setting-label{display:flex;align-items:center;min-height:var(--music-setting-option-height,24px)}
.ncm-quality-setting-content{min-width:0}
.ncm-quality-setting-options{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,7.1em),1fr));
    max-width:44em;gap:var(--music-setting-option-gap,8px 16px)}
.ncm-quality-setting-option{display:inline-flex;align-items:center;gap:8px;min-height:var(--music-setting-option-height,24px);
    font:inherit;white-space:nowrap;cursor:pointer}
.ncm-quality-setting-radio{appearance:none;box-sizing:border-box;flex:none;width:16px;height:16px;margin:0;
    border:1px solid var(--colorBlack7,#a3aab8);border-radius:50%;cursor:pointer}
.ncm-quality-setting-radio:checked{border-color:var(--colorPrimary1,#ff3348);
    background:radial-gradient(circle,var(--colorPrimary1,#ff3348) 4px,transparent 4.5px)}
.ncm-quality-setting-radio:focus-visible{outline:2px solid var(--colorPrimary1,#ff3348);outline-offset:2px}
.ncm-quality-setting-radio:disabled{opacity:.55;cursor:default}
.ncm-quality-setting-radio:disabled + span{opacity:.55;cursor:default}
.ncm-quality-setting-status:not(:empty){margin-top:4px;font-size:.9em}
.ncm-quality-button:hover,.ncm-quality-button[aria-expanded=true]{color:#ba8c45;opacity:1}
.ncm-quality-detail:hover,.ncm-quality-detail[aria-expanded=true]{color:var(--q-control-fg,inherit);background:#8882}
.ncm-quality-panel{--q-bg:#fff;--q-fg:#292a30;--q-muted:#909098;--q-hover:#f7f5f1;position:fixed;z-index:2147483000;display:flex;flex-direction:column;box-sizing:border-box;max-height:calc(100vh - 24px);color:var(--q-fg);background:var(--q-bg);border:1px solid rgba(128,128,128,.14);border-radius:14px;box-shadow:0 8px 36px #0003;font-family:inherit;font-size:13px;overflow:hidden;text-align:left}
.ncm-quality-panel[hidden]{display:none}
.ncm-quality-panel[data-theme=dark]{--q-bg:#26262c;--q-fg:#efeff2;--q-muted:#96969f;--q-hover:#333238}
.ncm-quality-header{display:flex;align-items:center;justify-content:space-between;padding:16px 20px 10px;font-size:16px;font-weight:600;flex-shrink:0}
.ncm-quality-close{border:0;background:none;color:var(--q-muted);font:22px/24px sans-serif;cursor:pointer;padding:0 2px}
.ncm-quality-list{overflow-y:auto;padding:0 8px 8px;overscroll-behavior:contain}
.ncm-quality-group{padding:10px 12px 5px;color:var(--q-muted);font-size:11px}
.ncm-quality-row{display:flex;align-items:center;gap:13px;width:100%;padding:10px 12px;border:0;border-radius:8px;background:none;color:var(--q-fg);font:inherit;text-align:left;cursor:pointer}
.ncm-quality-row:hover,.ncm-quality-row:focus-visible{background:var(--q-hover);outline:none}
.ncm-quality-row:disabled{cursor:default;opacity:.48}
.ncm-quality-row:disabled:hover{background:none}
.ncm-quality-icon{display:flex;align-items:center;justify-content:center;width:43px;height:31px;flex-shrink:0;color:#ae8242;background:linear-gradient(140deg,#ead0a629,#d5b27a12);border:1px solid #c7a57255;border-radius:6px;font-size:9px;letter-spacing:-.3px;font-weight:700}
.ncm-quality-text{display:flex;flex-direction:column;gap:4px;flex:1;min-width:0}
.ncm-quality-name{display:flex;align-items:center;gap:7px;font-size:13px;white-space:nowrap}
.ncm-quality-tier{font-size:8px;line-height:13px;letter-spacing:.3px;padding:0 4px;color:#8c632e;background:linear-gradient(110deg,#f8e5c3,#d9b980);border-radius:3px;font-weight:600}
.ncm-quality-description{color:var(--q-muted);font-size:11px;line-height:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ncm-quality-check{visibility:hidden;color:#bc8d46;font-size:19px;width:18px;text-align:center;flex-shrink:0}
.ncm-quality-row[aria-checked=true] .ncm-quality-check{visibility:visible}
.ncm-quality-row[aria-checked=true] .ncm-quality-name{color:#b88a43}
.ncm-quality-footer{padding:11px 20px;color:var(--q-muted);border-top:1px solid #8882;font-size:11px;line-height:17px;flex-shrink:0}
`;
    let attempts = 0;
    const timer = setInterval(() => { if (mount() || ++attempts >= 600) clearInterval(timer); }, 100);
    window.addEventListener('pagehide', () => {
        clearInterval(timer);
        for (const [id, request] of nativeRequests) {
            takeNative(id);
            nativeHandler.postMessage(JSON.stringify({event: 'cancel', id}));
        }
        nativeRequests.clear();
    });
})();
