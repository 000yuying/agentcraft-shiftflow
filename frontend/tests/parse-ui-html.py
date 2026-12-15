"""以標準庫解析實際 HTML；非 void 元素的斜線不視為閉合。

這是針對展示頁的解析回歸輔助，不替代瀏覽器完整 HTML5 修復及版面測試。
"""
import json
import sys
from html.parser import HTMLParser

VOID = set('area base br col embed hr img input link meta param source track wbr'.split())


class TemplateParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.root = {'tag': '', 'children': []}
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = {'tag': tag, 'open': self.get_starttag_text().removesuffix('/>') + '>' if self.get_starttag_text().endswith('/>') else self.get_starttag_text(), 'children': []}
        self.stack[-1]['children'].append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        # HTML 的自閉合標記只適用 void／外來元素，ui-* 仍會保持開啟。
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i]['tag'] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1]['children'].append(data)

    def handle_entityref(self, name):
        self.handle_data('&' + name + ';')

    def handle_charref(self, name):
        self.handle_data('&#' + name + ';')


def serialize(node):
    if isinstance(node, str):
        return node
    inner = ''.join(map(serialize, node['children']))
    if not node['tag']:
        return inner
    return node['open'] + inner + ('' if node['tag'] in VOID else '</' + node['tag'] + '>')


parser = TemplateParser()
parser.feed(sys.stdin.read())
print(json.dumps(serialize(parser.root)))
