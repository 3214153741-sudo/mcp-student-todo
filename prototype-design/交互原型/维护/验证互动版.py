"""从任意目录用项目开发环境的 Python 运行此文件。需要本机已安装 Microsoft Edge。"""
from datetime import datetime, timezone
import re
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

def verify():
    prototype=Path(__file__).resolve().parents[1]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1140,'height':780})
        page.set_default_timeout(7000)
        page.clock.set_fixed_time(datetime(2026,11,21,10,tzinfo=timezone.utc))
        errors=[]
        page.on('pageerror',lambda err:errors.append(str(err)))
        page.goto((prototype/'学业管家_墨刀互动版.html').as_uri())
        def button(name): return page.get_by_role('button',name=name,exact=True)
        def label(name):
            if name == '搜索待办':
                return page.get_by_role('searchbox',name=name)
            return page.locator('label.field').filter(has=page.get_by_text(name,exact=True)).locator('input,select,textarea')
        def go(name): button(name).click()
        go('导入');go('微信通知')
        label('指定群名或私聊备注').fill('演示助教');label('会话类型').select_option('私聊');go('订阅会话')
        go('模拟收到新通知');go('核对此通知');label('任务名称').fill('验收用通信报告')
        label('截止时间（北京时间）').fill('2026-12-08T13:40');go('确认保存选中内容')
        expect(page.get_by_text('已转为待办',exact=True)).to_be_visible()
        go('待办');label('搜索待办').fill('验收用通信');expect(page.locator('#rows article')).to_have_count(1)
        go('导入');go('本地手动录入');label('选择任务').select_option(label='验收用通信报告')
        label('截止时间（北京时间）').fill('2026-12-10T14:55');go('保存修改')
        go('我的');page.locator('[data-act=personalReminders]').click();expect(page.get_by_text('2026-12-10 13:55 · 提前 60 分钟')).to_be_visible()
        go('待办');go('下一月');expect(button('2026-12-08，0项待办')).to_be_visible();go('2026-12-10，1项待办')
        expect(page.locator('#rows article')).to_have_count(1)
        go('导入');label('任务状态').select_option('true');go('保存修改');go('待办')
        expect(page.locator('#rows article')).to_have_count(0)
        go('导入');label('选择任务').select_option('');label('任务名称').fill('待定日期');go('确认新建')
        go('AI 读入');go('学习通');go('模拟扩展采集此页');go('生成候选任务');label('课程评分点').fill('期中报告占 25%');go('确认保存选中内容')
        go('我的');button('查看 / 编辑').first.click();expect(label('评分规则')).to_have_value(re.compile('25%'))
        go('导入');go('个人备忘')
        for mode,title in [('录音','准备课堂展示'),('图片','提交微积分习题')]:
            go(mode);go('读取示例并核对');expect(label('任务名称')).to_have_value(title);go('返回材料')
        go('文本');label('备忘录文本').fill('验收材料');go('进入材料核对');expect(label('任务名称')).to_have_value('')
        expect(page.get_by_text('验收材料',exact=True)).to_be_visible();go('返回材料')
        go('我的');go('模型');label('服务商').select_option('Claude');label('模型名称').fill('演示模型')
        label('演示密钥').fill('example-placeholder');go('检查配置格式');go('保存配置')
        assert 'example-placeholder' not in page.evaluate('JSON.stringify(localStorage)')
        page.reload();go('模型');expect(label('模型名称')).to_have_value('演示模型')
        go('学习复盘');label('截止月份').fill('2026-12');expect(page.locator('.stat').filter(has_text='完成率').locator('strong')).to_have_text('100%')
        go('待办');page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
        print('PASS: notification, confirmation, search, reschedule, calendar, reminders, completion, manual entry, course import, memo, media samples, model preferences, monthly stats and mobile width')
        browser.close()

if __name__=='__main__':
    verify()
