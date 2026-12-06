// Django проверяет CSRF-токен и права пользователя для каждого запроса.
async function postForm(url, fields) {
    const token = document.querySelector('[name=csrfmiddlewaretoken]').value;
    const response = await fetch(url, {
        method: 'POST',
        mode: 'same-origin',
        headers: {'X-CSRFToken': token},
        body: new URLSearchParams(fields)
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Не удалось сохранить изменение.');
    return data;
}

document.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-vote-url] button[data-value]');
    if (!button) return;
    const box = button.closest('[data-vote-url]');
    if (box.dataset.busy) return;
    box.dataset.busy = '1';
    try {
        const data = await postForm(box.dataset.voteUrl, {value: button.dataset.value});
        box.querySelector('.score').textContent = data.rating;
        for (const item of box.querySelectorAll('button')) {
            item.disabled = Number(item.dataset.value) === data.value;
            item.title = item.disabled ? 'Вы уже поставили эту оценку' : '';
        }
    } catch (error) {
        alert(error.message);
    } finally {
        delete box.dataset.busy;
    }
});

const searchForm = document.querySelector('[data-search-url]');
if (searchForm) {
    const input = searchForm.querySelector('input');
    const suggestions = document.querySelector('#search-suggestions');
    let timer;
    let pendingSearch;

    function closeSuggestions() {
        clearTimeout(timer);
        pendingSearch?.abort();
        suggestions.hidden = true;
    }

    input.addEventListener('input', () => {
        closeSuggestions();
        const query = input.value.trim();
        if (query.length < 2) return;
        timer = setTimeout(async () => {
            const request = new AbortController();
            pendingSearch = request;
            const url = new URL(searchForm.dataset.searchUrl, location.origin);
            url.searchParams.set('q', query);
            try {
                const response = await fetch(url, {signal: request.signal});
                if (!response.ok) return;
                const data = await response.json();
                if (request.signal.aborted) return;
                suggestions.replaceChildren();
                for (const result of data.results) {
                    const item = document.createElement('li');
                    const link = document.createElement('a');
                    link.className = 'list-group-item list-group-item-action';
                    link.href = result.url;
                    link.textContent = result.title;
                    item.append(link);
                    suggestions.append(item);
                }
                suggestions.hidden = data.results.length === 0;
            } catch (error) {
                if (error.name !== 'AbortError') console.error(error);
            }
        }, 300);
    });

    searchForm.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
            closeSuggestions();
            input.focus();
        }
    });
    document.addEventListener('pointerdown', (event) => {
        if (!searchForm.contains(event.target)) closeSuggestions();
    });
}

const answers = document.querySelector('#answers');
if (answers) {
    let pendingRefresh;

    async function refreshAnswers() {
        pendingRefresh?.abort();
        const request = new AbortController();
        pendingRefresh = request;
        const url = new URL(answers.dataset.answersUrl, location.origin);
        url.searchParams.set('page', answers.dataset.page);
        try {
            const response = await fetch(url, {cache: 'no-store', signal: request.signal});
            if (!response.ok) throw new Error('Не удалось обновить ответы.');
            const html = await response.text();
            if (request.signal.aborted) return;
            const fragment = new DOMParser().parseFromString(html, 'text/html').querySelector('#answer-list');
            document.querySelector('#answer-list').replaceWith(fragment);
            for (const count of document.querySelectorAll('[data-question-answer-count]')) {
                count.textContent = fragment.dataset.answerCount;
            }
        } catch (error) {
            if (error.name !== 'AbortError') throw error;
        }
    }

    answers.addEventListener('click', async (event) => {
        const button = event.target.closest('[data-correct-url]');
        if (!button || answers.dataset.busy) return;
        answers.dataset.busy = '1';
        try {
            await postForm(button.dataset.correctUrl, {answer: button.dataset.answer});
            await refreshAnswers();
        } catch (error) {
            alert(error.message);
        } finally {
            delete answers.dataset.busy;
        }
    });

    if (answers.dataset.centrifugoUrl && typeof Centrifuge !== 'undefined') {
        const client = new Centrifuge(answers.dataset.centrifugoUrl, {
            getToken: async () => {
                const response = await fetch(answers.dataset.tokenUrl, {cache: 'no-store'});
                if (!response.ok) throw new Error('Не удалось подключить обновление ответов.');
                return (await response.json()).token;
            }
        });
        const subscription = client.newSubscription(answers.dataset.channel);
        const firstPage = answers.dataset.page === '1';
        subscription.on('subscribed', () => {
            if (firstPage) refreshAnswers().catch(console.error);
        });
        subscription.on('publication', () => {
            if (firstPage) {
                refreshAnswers().catch(console.error);
            } else {
                document.querySelector('#new-answer-alert').hidden = false;
            }
        });
        subscription.subscribe();
        client.connect();
    }
}
