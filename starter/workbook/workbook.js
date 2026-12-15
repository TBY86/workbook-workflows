// Opens a small definition card when a learner taps a marked term; quiz-rung terms also offer their quiz.
(function () {
    const tip = document.getElementById('glossTip');
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    function quizHtml(pool) {
        return pool.questions.map((q, i) => `<fieldset class="glossQuiz" data-answer="${esc(q.answer)}"><legend>${esc(q.question)}</legend>` +
            Object.entries(q.choices).map(([k, v]) => `<label><input type="radio" name="q${i}" value="${esc(k)}"> ${esc(v)}</label>`).join('') +
            '<p class="glossQuizResult" aria-live="polite"></p></fieldset>').join('');
    }
    function open(el) {
        const entry = lookupRegistryEntry(el.textContent);
        if (!entry) return;
        let html = `<strong>${esc(entry.termLabel)}</strong><p>${esc(entry.definition)}</p>`;
        if (entry.citation) html += `<p class="glossCite">${esc(entry.citation)}</p>`;
        const pool = entry.quizPoolId && typeof quizRegistry !== 'undefined' && quizRegistry[entry.quizPoolId];
        if (el.dataset.gloss === 's3' && pool) html += quizHtml(pool);
        tip.innerHTML = html + '<button type="button" class="glossClose">Close</button>';
        const r = el.getBoundingClientRect();
        tip.style.top = `${window.scrollY + r.bottom + 6}px`;
        tip.style.left = `${Math.max(8, Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - 340))}px`;
        tip.hidden = false;
        tip.querySelector('.glossClose').focus();
    }
    document.addEventListener('click', e => {
        const mark = e.target.closest('[data-gloss]');
        if (mark && mark.dataset.gloss !== 'base') { open(mark); return; }
        if (e.target.closest('.glossClose') || !e.target.closest('#glossTip')) tip.hidden = true;
    });
    document.addEventListener('change', e => {
        const fs = e.target.closest('.glossQuiz');
        if (fs) fs.querySelector('.glossQuizResult').textContent = e.target.value === fs.dataset.answer ? 'Correct.' : 'Not quite. Try again.';
    });
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') tip.hidden = true;
        if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('[data-gloss]')) { e.preventDefault(); open(e.target); }
    });
    document.querySelectorAll('[data-gloss]:not([data-gloss="base"])').forEach(el => { el.tabIndex = 0; el.setAttribute('role', 'button'); });
})();
