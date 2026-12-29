/* Runs FancyMaps.heldout.controlled off the page's thread; the newest request of a slot wins, results are cached. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const L = F.live = F.live || {};
  const cache = new Map(), running = new Map();

  const worker = () => {
    const code = 'const lib=' + F.heldout.source + ';onmessage=(e)=>postMessage({done:lib.controlled(e.data,(p)=>postMessage({p}))});';
    return new Worker(URL.createObjectURL(new Blob([code], { type: 'text/javascript' })));
  };
  /**
   * The result for `key`, computed once.
   * @param {string} slot requests of one slot replace each other
   * @param {string} key what the result depends on
   * @param {function(): object} input arguments of controlled()
   * @param {function(number)=} progress
   * @returns {Promise<object|null|undefined>} undefined when replaced
   */
  L.run = (slot, key, input, progress) => {
    if (cache.has(key)) return Promise.resolve(cache.get(key));
    const old = running.get(slot);
    if (old) { if (old.key === key) return old.promise; old.stop(); }
    const job = { key };
    job.promise = new Promise((resolve) => {
      const end = (result, keep) => {
        running.delete(slot);
        if (keep) { cache.set(key, result); if (cache.size > 24) cache.delete(cache.keys().next().value); }
        resolve(result);
      };
      let thread = null;
      try { thread = worker(); } catch (e) { setTimeout(() => end(F.heldout.controlled(input(), progress), true), 0); job.stop = () => {}; return; }
      job.stop = () => { thread.terminate(); running.delete(slot); resolve(undefined); };
      thread.onmessage = (e) => {
        if (e.data.p !== undefined) { if (progress) progress(e.data.p); return; }
        thread.terminate();
        end(e.data.done, true);
      };
      thread.onerror = () => { thread.terminate(); end(null, false); };
      thread.postMessage(input());
    });
    running.set(slot, job);
    return job.promise;
  };
})(typeof window !== 'undefined' ? window : globalThis);
