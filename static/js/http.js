window.AIntranet.postJSON = (url, body) => fetch(url, {
    method: 'POST',
    mode: 'same-origin',
    headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content,
    },
    body: JSON.stringify(body),
});
