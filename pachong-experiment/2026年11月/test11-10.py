import urllib.robotparser
import requests
import re
from bs4 import BeautifulSoup
# 设置http头部属性
http_headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36 Edg/146.0.0.0',
    'Accept': 'text/html'
}
# 使用关键词集合方式来定义"军训"主题
topic_words = {'口号', '学生', '军训', '队列', '连队', '训练', '教官', '军姿', '嘹亮'}
website = 'https://news.fudan.edu.cn/'
get_url = 'https://news.fudan.edu.cn/zhxw/list114.htm'

robot_parser = urllib.robotparser.RobotFileParser()
robot_parser.set_url(website+'/robots.txt')
robot_parser.read()
# 确保Robots中许可访问
if robot_parser.can_fetch('*', get_url):
    response = requests.get(get_url, headers=http_headers)
    response.encoding = response.apparent_encoding
    content = response.text
    # 方法一：正则提取形如<div class="news_title"><a href='/2024/0901/c5a142036/page.htm' 的字符串
    url_list = re.findall('<div class="news_title"><a href=\'[0-9a-z/]+\.htm', content, re.S)  # 采用正则表达式提取
    print(url_list)
    for url in url_list:
        url = url[33:]   # 33是超链接之前的子串长度
        print('url相似度计算获取的结果：', website+url)
        # 对获取到每一条新闻超链接，再次发起请求，获取每一篇新闻的正文
        resp_url = requests.get(website+url,headers=http_headers)
        resp_url.encoding = resp_url.apparent_encoding
        content =resp_url.text
        #
        soup =BeautifulSoup(content,'lxml')
        ps =soup.select('div.wp_articlecontent > p')
        # for p in ps:
        #     p =p.text
            # print(p.text)
        p= ''
        doc_word = []
        for p in ps:
            p = p.text.strip("\n")
            if p != "":
                d = []
                for w in list(jieba.cut(p, cut_all=True)):
                    if len(w) > 1 and w not in stoplist:
                        d.append(w)
                doc_word.append(d)
        print(doc_word)

