"""Local Chromium acceptance check against a disposable demo DB, never live stock."""
from pathlib import Path
from contextlib import closing
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
ART=ROOT/'test-artifacts'/'browser'
ART.mkdir(parents=True,exist_ok=True)
TEST=ART/str(time.time_ns())
TEST.mkdir()
shutil.copy2(ROOT/'data/demo.db',TEST/'demo.db')
os.link(ROOT/'data/retail.db',TEST/'retail.db')
env={**os.environ,'RETAIL_DB':str(TEST/'demo.db'),'PYTHONIOENCODING':'utf-8'}
log=(TEST/'server.log').open('w',encoding='utf8')
server=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py','--server.address=127.0.0.1','--server.port=8766','--server.headless=true','--server.enableAgentApi=true'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
results=[]


def select(page,label,value):
    field=page.get_by_role('combobox',name=label,exact=True)
    field.fill(str(value))
    page.get_by_role('option',name=str(value),exact=True).click()


def ready(page,title):
    page.get_by_role('heading',name=title,exact=True).wait_for(timeout=30000)
    page.locator('[data-testid="stStatusWidget"]').wait_for(state='hidden',timeout=30000)
    page.locator('[data-testid="stRadio"]').first.wait_for(timeout=30000)
    errors=page.locator('[data-testid="stException"]').all_text_contents()
    assert not errors,errors


def navigate(page,title):
    page.locator('[data-testid="stRadio"]').get_by_text(title,exact=True).click()
    ready(page,title)


def login(page,user,password):
    page.get_by_role('textbox',name='Tên đăng nhập',exact=True).fill(user)
    page.get_by_role('textbox',name='Mật khẩu',exact=True).fill(password)
    page.get_by_role('button',name='Đăng nhập',exact=True).click()
    ready(page,'Tổng quan')


try:
    for _ in range(60):
        try:
            with urllib.request.urlopen('http://127.0.0.1:8766/_stcore/health',timeout=1) as response:
                if response.read()==b'ok':break
        except Exception: time.sleep(.5)
    else: raise RuntimeError('Streamlit did not start')
    with urllib.request.urlopen('http://127.0.0.1:8766/_stcore/agent/openapi.json') as response:
        schema=json.load(response)
    request=urllib.request.Request('http://127.0.0.1:8766/_stcore/agent/interact',data=b'{}',headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request) as response: snapshot=json.load(response)
    assert snapshot['status']=='ready'
    results.append(dict(check='running_agent_api',status='passed',streamlit=schema['info']['x-streamlit-version']))
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={'width':1440,'height':1050},device_scale_factor=1)
        browser_errors=[]
        page.on('pageerror',lambda error:browser_errors.append(str(error)))
        page.goto('http://127.0.0.1:8766')
        page.get_by_role('button',name='Đăng nhập',exact=True).wait_for(timeout=30000)
        page.screenshot(path=str(TEST/'login.png'),full_page=True)
        for user,password in [('manager','Manager123!'),('staff','Staff123!')]:
            login(page,user,password)
            options=page.get_by_role('radio').all_text_contents()
            # Read labels from the radio group; each native radio has a stable accessible name.
            labels=page.locator('[data-testid="stRadio"] label').all_text_contents()[1:]
            assert len(labels)==(8 if user=='manager' else 5),(user,labels)
            for i,title in enumerate(labels):
                navigate(page,title)
                page.screenshot(path=str(TEST/f'{user}_{i+1}.png'),full_page=True)
                results.append(dict(check='page',actor=user,page=title,status='passed'))
            if user=='manager':
                navigate(page,'Quản trị')
                for section in ['Danh mục','Nhà cung cấp','Tài khoản','Sản phẩm']:
                    page.get_by_text(section,exact=True).last.click()
                    page.locator('[data-testid="stStatusWidget"]').wait_for(state='hidden')
                    assert page.locator('[data-testid="stException"]').count()==0
                    results.append(dict(check='admin_section',section=section,status='passed'))
            page.get_by_role('button',name='Đăng xuất',exact=True).click()
            page.get_by_role('button',name='Đăng nhập',exact=True).wait_for()
        # Staff creates a real pending receipt; manager approves it in the browser.
        with closing(sqlite3.connect(TEST/'demo.db')) as db:
            pid,before=db.execute("SELECT product_id,qty FROM operational_stock WHERE store_id='STR-1006' AND qty>=10 ORDER BY product_id LIMIT 1").fetchone()
        login(page,'staff','Staff123!')
        navigate(page,'Nhập – xuất – kiểm kê')
        select(page,'SKU',pid)
        page.get_by_role('spinbutton',name='Số lượng (kiểm kê: số đếm thực tế)',exact=True).fill('2')
        page.get_by_role('textbox',name='Ghi chú',exact=True).fill('Chromium acceptance check - disposable DB')
        page.get_by_role('button',name='Tạo phiếu chờ duyệt',exact=True).click()
        page.get_by_text('Đã lưu thay đổi.',exact=True).wait_for()
        with closing(sqlite3.connect(TEST/'demo.db')) as db:
            mid=db.execute('SELECT max(id) FROM movements').fetchone()[0]
            assert db.execute('SELECT status FROM movements WHERE id=?',(mid,)).fetchone()[0]=='pending'
            assert db.execute("SELECT qty FROM operational_stock WHERE product_id=? AND store_id='STR-1006'",(pid,)).fetchone()[0]==before
        page.get_by_role('button',name='Đăng xuất',exact=True).click()
        login(page,'manager','Manager123!')
        navigate(page,'Nhập – xuất – kiểm kê')
        page.get_by_role('combobox',name='Phiếu chờ duyệt',exact=True).wait_for()
        page.get_by_role('button',name='Duyệt và cập nhật tồn',exact=True).click()
        page.get_by_text('Đã lưu thay đổi.',exact=True).wait_for()
        with closing(sqlite3.connect(TEST/'demo.db')) as db:
            assert db.execute("SELECT qty FROM operational_stock WHERE product_id=? AND store_id='STR-1006'",(pid,)).fetchone()[0]==before+2
            assert db.execute('SELECT COUNT(*) FROM stock_ledger WHERE movement_id=?',(mid,)).fetchone()[0]==1
        results.append(dict(check='staff_receipt_manager_approval',status='passed'))
        navigate(page,'Báo cáo thống kê')
        page.screenshot(path=str(TEST/'receipt_report.png'),full_page=True)
        # Mobile-width rendering and keyboard reachability on the login form.
        page.get_by_role('button',name='Đăng xuất',exact=True).click()
        page.set_viewport_size({'width':390,'height':844})
        page.get_by_role('textbox',name='Tên đăng nhập',exact=True).focus()
        page.keyboard.press('Tab')
        assert page.get_by_role('textbox',name='Mật khẩu',exact=True).evaluate('(el)=>el===document.activeElement')
        page.screenshot(path=str(TEST/'mobile_login.png'),full_page=True)
        results.append(dict(check='mobile_login_keyboard',status='passed'))
        assert not browser_errors,browser_errors
        browser.close()
    (ROOT/'results/browser_verification.json').write_text(json.dumps(dict(checks=results,screenshots=str(TEST.relative_to(ROOT)),database='disposable copy',browser='Chromium',page_errors=[]),ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(results,ensure_ascii=True))
finally:
    server.terminate()
    server.wait(timeout=20)
    log.close()
