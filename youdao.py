# -*- coding: utf-8 -*-
"""Youdao Script Filter entry point (compatible with Python 2.7 and 3.x)."""
from __future__ import print_function

import hashlib
import json
import os
import sys
import tempfile
import time
import uuid

try:
    from urllib.parse import urlencode
    from urllib.request import urlopen
except ImportError:  # Python 2
    from urllib import urlencode
    from urllib2 import urlopen

try:
    text_type = unicode
except NameError:
    text_type = str

API_URL = 'https://openapi.youdao.com/api'
DEBOUNCE_SECONDS = 0.45
ERRORS = {
    '101': '缺少必填参数', '102': '不支持的语言类型', '103': '翻译文本过长',
    '108': 'appKey 无效', '110': '无有效服务实例', '111': '开发者账号无效',
    '113': 'q 不能为空', '202': '签名校验失败', '203': '访问 IP 不在白名单中',
    '205': '应用平台类型不匹配', '206': '时间戳无效', '207': '重复请求',
    '401': '账户欠费或停用', '411': '访问频率受限，请稍后再试',
    '412': '长请求过于频繁，请稍后再试', '500': '有道翻译服务失败',
}


def to_text(value):
    if isinstance(value, text_type):
        return value
    return value.decode('utf-8')


def json_stdout(payload):
    data = json.dumps(payload, ensure_ascii=False)
    if sys.version_info[0] < 3:
        data = data.encode('utf-8')
    sys.stdout.write(data)


def item(title, subtitle='', arg='', icon='icon.png', valid=True):
    return {'title': title, 'subtitle': subtitle, 'arg': arg,
            'valid': valid, 'icon': {'path': icon}}


def cache_dir():
    path = os.getenv('alfred_workflow_cache')
    if not path:
        path = os.path.join(tempfile.gettempdir(), 'whyliam.workflows.youdao')
    if not os.path.isdir(path):
        try:
            os.makedirs(path)
        except OSError:
            pass
    return path


def atomic_write(path, value):
    temporary = '%s.%s' % (path, uuid.uuid4().hex)
    with open(temporary, 'w') as handle:
        handle.write(value)
    try:
        os.rename(temporary, path)
    except OSError:
        try:
            os.remove(path)
        except OSError:
            pass
        os.rename(temporary, path)


def is_latest_query(query):
    """Only the final keystroke after a short idle period reaches Youdao."""
    marker = os.path.join(cache_dir(), 'latest-query')
    token = '%s\t%s' % (uuid.uuid4().hex, query)
    atomic_write(marker, token)
    time.sleep(DEBOUNCE_SECONDS)
    try:
        with open(marker, 'r') as handle:
            return handle.read() == token
    except IOError:
        return False


def truncate(query):
    return query if len(query) <= 20 else query[:10] + str(len(query)) + query[-10:]


def request_translation(query):
    app_id = os.getenv('zhiyun_id', '').strip()
    app_key = os.getenv('zhiyun_key', '').strip()
    if not app_id or not app_key:
        return {'errorCode': '108'}
    salt = str(uuid.uuid4())
    curtime = str(int(time.time()))
    sign_source = app_id + truncate(query) + salt + curtime + app_key
    sign = hashlib.sha256(sign_source.encode('utf-8')).hexdigest()
    params = {'q': query, 'from': 'auto', 'to': 'auto', 'appKey': app_id,
              'salt': salt, 'sign': sign, 'signType': 'v3', 'curtime': curtime}
    try:
        response = urlopen(API_URL + '?' + urlencode(params), timeout=10)
        return json.loads(to_text(response.read()))
    except Exception:
        return {'errorCode': '500'}


def history_path():
    return os.path.join(cache_dir(), 'history.jsonl')


def add_history(query, title, arg):
    try:
        record = json.dumps({'query': query, 'title': title, 'arg': arg}, ensure_ascii=False) + '\n'
        if sys.version_info[0] < 3:
            record = record.encode('utf-8')
        with open(history_path(), 'a') as handle:
            handle.write(record)
    except IOError:
        pass


def history_items():
    try:
        with open(history_path(), 'r') as handle:
            rows = handle.readlines()[-10:]
    except IOError:
        return []
    return [item(row['title'], '历史查询: ' + row['query'], row['arg'])
            for row in (json.loads(line) for line in reversed(rows))]


def is_english(query):
    return not any(u'\u4e00' <= char <= u'\u9fff' for char in query)


def results(query, response):
    code = str(response.get('errorCode', '500'))
    if code != '0':
        return [item(code + ' ' + ERRORS.get(code, '有道翻译失败'), icon='icon_error.png')]
    english = is_english(query)
    output = []
    for translation in response.get('translation', []):
        translation = to_text(translation)
        arg = '$%'.join([query, translation, query if english else translation, '', ''])
        add_history(query, translation, arg)
        output.append(item(translation, '翻译结果', arg))
    basic = response.get('basic') or {}
    phonetic = basic.get('us-phonetic') or basic.get('uk-phonetic') or basic.get('phonetic')
    if phonetic:
        title = '[%s]' % to_text(phonetic)
        arg = '$%'.join([query, title, query if english else '', '' if english else query, ''])
        output.append(item(title, '有道发音', arg, 'icon_phonetic.png'))
    for explain in basic.get('explains', [])[:8]:
        explain = to_text(explain)
        arg = '$%'.join([query, explain, query if english else '', explain if not english else '', ''])
        output.append(item(explain, '简明释意', arg, 'icon_phonetic.png'))
    for web in response.get('web') or []:
        for value in web.get('value', [])[:3]:
            value = to_text(value)
            arg = '$%'.join([query, value, query if english else value, '', ''])
            output.append(item(value, '网络翻译: ' + to_text(web.get('key', '')), arg, 'icon_web.png'))
    return output or [item('没有找到翻译结果', icon='icon_error.png')]


def main():
    query = to_text(sys.argv[1]).strip() if len(sys.argv) > 1 else u''
    if query == '*':
        json_stdout({'items': history_items()})
        return
    if not query:
        json_stdout({'items': []})
        return
    if not is_latest_query(query):
        json_stdout({'items': []})
        return
    json_stdout({'items': results(query, request_translation(query))})


if __name__ == '__main__':
    main()
