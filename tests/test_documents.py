"""Document downloads."""


def _add_document(tmp_path, user_id: int) -> int:
    from models import Document

    path = tmp_path / 'handbook.txt'
    path.write_text('Employee handbook', encoding='utf-8')
    return Document.create(
        'Handbook', 'Company handbook', 'manuales', 'handbook.txt',
        str(path), path.stat().st_size, 'text/plain', user_id,
    )


def test_download_returns_the_file_and_counts_it(client, login_as, tmp_path):
    from database import execute_query

    user = login_as(client, 'employee')
    doc_id = _add_document(tmp_path, user['id'])

    response = client.get(f'/documents/download/{doc_id}')

    assert response.status_code == 200
    assert response.data == b'Employee handbook'
    assert 'handbook.txt' in response.headers['Content-Disposition']
    row = execute_query('SELECT descargas FROM documentos WHERE id = %s', (doc_id,), fetch=True)
    assert row[0]['descargas'] == 1


def test_download_of_unknown_document_redirects(client, login_as):
    login_as(client, 'employee')

    response = client.get('/documents/download/999999')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/documents/')
