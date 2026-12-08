"""Real Streamlit script tests against a disposable operational database."""
from pathlib import Path
import shutil
import pytest
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def app(monkeypatch,tmp_path):
    if not (ROOT/'data/demo.db').exists(): pytest.skip('Requires local data bundle and initialized demo database')
    shutil.copy2(ROOT/'data/demo.db',tmp_path/'demo.db')
    # Connect attaches historical facts read-only alongside the disposable demo.
    (tmp_path/'retail.db').hardlink_to(ROOT/'data/retail.db')
    monkeypatch.setenv('RETAIL_DB',str(tmp_path/'demo.db'))
    return AppTest.from_file(str(ROOT/'app.py'),default_timeout=30)


@pytest.mark.parametrize('username,password',[('manager','Manager123!'),('staff','Staff123!')])
def test_login_and_every_allowed_page(app,username,password):
    app.run()
    assert not app.exception
    app.text_input(key='login_username').set_value(username)
    app.text_input(key='login_password').set_value(password)
    app.button(key='login_submit').click().run()
    assert not app.exception
    options=list(app.radio(key='navigation').options)
    assert len(options)==(8 if username=='manager' else 5)
    for page in options:
        app.radio(key='navigation').set_value(page).run()
        assert not app.exception, (page,[e.message for e in app.exception])
        assert not app.error, (page,[e.value for e in app.error])
    app.button(key='logout').click().run()
    assert not app.exception
    assert app.text_input(key='login_username')


def test_invalid_login(app):
    app.run()
    app.text_input(key='login_username').set_value('manager')
    app.text_input(key='login_password').set_value('incorrect')
    app.button(key='login_submit').click().run()
    assert app.error and not app.exception


def test_catalog_crud_and_product_editor_selection(app):
    app.session_state['user']='manager'
    app.run()
    app.radio(key='navigation').set_value('Quản trị').run()
    selected=app.selectbox(key='admin_product').options[1]
    app.selectbox(key='admin_product').set_value(selected).run()
    assert app.text_input(key='product_'+selected+'_id').value==selected
    app.selectbox(key='admin_product').set_value('Thêm mới').run()
    assert app.text_input(key='product_new_id').value==''
    app.segmented_control(key='admin_section').set_value('Danh mục').run()
    app.text_input(key='catalog_categories_new_name').set_value('Acceptance category')
    app.button(key='catalog_submit_categories').click().run()
    assert not app.exception and not app.error
    app.selectbox(key='catalog_selected_categories').set_value('Acceptance category').run()
    app.button(key='catalog_delete_categories').click().run()
    assert 'Acceptance category' not in app.selectbox(key='catalog_selected_categories').options


def test_new_forecast_and_inventory_results(app):
    app.session_state['user']='manager'
    app.run()
    app.radio(key='navigation').set_value('Dự báo AI/ML').run()
    app.selectbox(key='forecast_version').set_value('Nâng cấp sau khi đã xem Test').run()
    for span in [7,14,30]:
        app.selectbox(key='forecast_horizon').set_value(span).run()
        assert not app.exception and not app.error
        assert app.warning
    app.radio(key='navigation').set_value('Thực nghiệm tồn kho').run()
    app.selectbox(key='experiment_version').set_value('Dự báo nâng cấp direct / recursive').run()
    for fraction in [.5,.75,1.]:
        app.selectbox(key='experiment_fraction').set_value(fraction).run()
        assert not app.exception and not app.error
