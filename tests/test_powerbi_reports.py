"""Power BI reports keep their filter metadata, and screenshots stay off unless enabled."""

FILTERS = {'Region': {'table': 'Sales', 'column': 'Region', 'values': ['North', 'South']}}


def _report(user_id: int) -> int:
    from models import PowerBIReport

    return PowerBIReport.create(
        'Sales', 'Monthly sales', 'https://app.powerbi.com/view?r=abc', 'ventas', user_id,
        available_filters=FILTERS, embed_type='embedded',
    )


def test_get_by_id_returns_filters_as_a_dict(client, login_as):
    from models import PowerBIReport

    admin = login_as(client, 'admin')
    report = PowerBIReport.get_by_id(_report(admin['id']))

    assert report['available_filters'] == FILTERS


def test_editing_a_report_keeps_its_filters_and_embed_type(client, login_as):
    from models import PowerBIReport

    admin = login_as(client, 'admin')
    report_id = _report(admin['id'])

    response = client.post(f'/kpis/edit/{report_id}', data={
        'titulo': 'Sales 2027', 'descripcion': 'Monthly sales',
        'embed_url': 'https://app.powerbi.com/view?r=abc', 'categoria': 'ventas', 'activo': 'on',
    })

    assert response.status_code == 302
    report = PowerBIReport.get_by_id(report_id)
    assert report['titulo'] == 'Sales 2027'
    assert report['available_filters'] == FILTERS
    assert report['embed_type'] == 'embedded'


def test_screenshot_endpoint_is_off_unless_powerbi_is_enabled(client, login_as):
    admin = login_as(client, 'admin')
    report_id = _report(admin['id'])
    login_as(client, 'employee')

    response = client.get(f'/kpis/screenshot/{report_id}')

    assert response.status_code == 404
