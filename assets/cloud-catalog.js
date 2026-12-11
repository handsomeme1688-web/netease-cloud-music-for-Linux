/* Verify catalog matches before writing them to the signed-in music cloud. */
(() => {
    'use strict';
    let search, detail;
    let pending, requestId = 0;
    const songId = value => Number.isSafeInteger(Number(value)) && /^[1-9]\d{0,15}$/.test(value || '') ?
        String(value) : '';
    const normalize = value => String(value || '').normalize('NFKC').toLowerCase()
        .replace(/[\p{P}\p{Z}\s]/gu, '');
    const names = artists => (Array.isArray(artists) ? artists : []).map(item => item?.name).filter(Boolean);
    const matchesArtist = (artist, artists) => !artist || artists.some(candidate => normalize(artist) === normalize(candidate)) ||
        normalize(artist) === normalize(artists.join('、')) ||
        (artists.length > 1 && artist.split(/\s*(?:、|,|\/|&)\s*/).every(name =>
            normalize(name) && artists.some(candidate => normalize(name) === normalize(candidate))));
    const matchesTitle = (name, track) => [track.name, ...(track.alia || track.alias || [])]
        .some(candidate => normalize(candidate) === normalize(name));
    const validVersion = (track, duration) => {
        const actual = Number(track?.dt || track?.duration);
        return actual > 0 && duration > 0 && Math.abs(actual - duration) <= 2000;
    };

    function descriptor(track) {
        const name = String(track.name || '').trim();
        // Downloads from this application include the catalog ID in the filename.
        const file = /^(.*?) - (.+?) \[([1-9]\d{0,15})\](?: \[(?:超清母带|沉浸环绕声|网盘|FLAC|MP3)\])?(?:\.(?:flac|mp3|m4a|aac|wav|ogg|opus|ape|aiff|wma))?$/i.exec(name);
        const artist = names(track.artists).join('、');
        const stem = name.replace(/\.(?:flac|mp3|m4a|aac|wav|ogg|opus|ape|aiff|wma)$/i, '');
        const parts = stem.split(' - ');
        return {name: file?.[1] || (parts?.length === 2 ? parts[0] : stem),
            artist: artist || file?.[2] || (parts?.length === 2 ? parts[1] : ''),
            hint: songId(file?.[3]),
            duration: Number(track.duration)};
    }

    async function resolve(track) {
        const {name, artist, hint, duration} = descriptor(track);
        if (!name || !duration || (!hint && (!artist || !search))) return null;
        const controller = new AbortController();
        let timer;
        const deadline = new Promise((_, reject) => { timer = setTimeout(() => {
            controller.abort();
            reject(new Error('Catalog request timed out'));
        }, 3000); });
        const options = {signal: controller.signal};
        try {
            let id = hint;
            if (!id) {
                const data = await Promise.race([search({s: name + ' ' + artist, type: 1, limit: 16}, options), deadline]);
                if (data?.code === 404) return null;
                if (data?.code && data.code !== 200) throw new Error('Catalog search failed');
                const candidates = (data?.result?.songs || data?.data?.songs || []).filter(song => songId(song.id) &&
                    matchesTitle(name, song) && matchesArtist(artist, names(song.ar || song.artists)) &&
                    validVersion(song, duration));
                const ids = [...new Set(candidates.map(song => String(song.id)))];
                if (ids.length !== 1) return null;
                [id] = ids;
            }
            const data = await Promise.race([detail({c: JSON.stringify([{id: Number(id)}])}, options), deadline]);
            if (data?.code === 404) return null;
            if (data?.code && data.code !== 200) throw new Error('Catalog detail failed');
            const tracks = Array.isArray(data) ? data : data?.data || data?.songs || [];
            const track = tracks.find(item => String(item.id) === id);
            const artists = track?.artists || track?.ar;
            if (!track || Number(track.songType ?? track.t) !== 0 || (track.privilege?.status ?? track.privilege?.st) < 0 ||
                !validVersion(track, duration) ||
                !matchesTitle(name, track) || !matchesArtist(artist, names(artists))) return null;
            return id;
        } finally {
            clearTimeout(timer);
        }
    }

    function writeMatch(userId, cloudId, catalogId) {
        return new Promise((resolve, reject) => {
            if (pending) { reject(new Error('Cloud match already running')); return; }
            const id = ++requestId;
            const timer = setTimeout(() => {
                pending = null;
                reject(new Error('Cloud match timed out'));
            }, 22000);
            pending = {id, resolve, timer};
            window.dispatchEvent(new CustomEvent('ncm-cloud-match-write', {
                detail: JSON.stringify({id, userId, cloudId, catalogId})
            }));
        });
    }

    Object.defineProperty(window, '__musicCloudMatchReply', {value: (id, code) => {
        if (pending?.id !== id) return;
        const {resolve, timer} = pending;
        pending = null;
        clearTimeout(timer);
        resolve(code);
    }});

    async function synchronize(row, userId, stillSignedIn) {
        const cloudId = songId(row?.songId);
        const track = row?.origin;
        if (!cloudId || !track || String(track.id) !== cloudId) return 'skipped';
        if (row.matchType === 'matched' || Number(track.songType) === 0) return 'linked';
        const catalogId = await resolve(track);
        if (!catalogId || catalogId === cloudId || !stillSignedIn()) return 'skipped';
        const code = await writeMatch(userId, cloudId, catalogId);
        if (code === 200) return 'matched';
        return 'failed';
    }

    window.__musicCloudCatalogConnect = (find, read) => {
        search = find;
        detail = read;
    };
    window.__musicCloudSync = {synchronize, available: () => Boolean(detail)};
})();
