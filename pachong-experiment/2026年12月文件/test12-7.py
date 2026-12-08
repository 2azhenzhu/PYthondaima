#装饰器---闭包函数
# def test(fn):  #fn是普通形参
#     print("登录")
#     print("注册")
#     fn()
# def test2():
#     print("发送信息")
#
# test(test2 )

#标准版的装饰器
# 被装饰的函数
# def send():
#     print("发送信息")
# send()
# 闭包的三个条件
# 1.函数嵌套
# 2.内函数要使用外函数的局部变量
# 3.外函数的返回值是内函数的函数名
# def outer(fn):        #外层函数，fn是形参
#     def inner():        #内函数
#         fn()
#     return inner
# # print(outer(send))
# outer(send)()
#装饰器的原理：就是将原有的函数名重新定义为以原函数为参数的闭包
# 语法糖---格式：@装饰器名称
# def outer(fn):
#     def inner(name):
#         print(f"{name}登录...")
#         fn(name)
#     return inner
# @outer
# def send():
#     print("发送信息：恍然大悟")
# outer(send)()
# send()
# @outer
# def send2(name):
#     print("发送信息：呵呵呵")
# send2('张子晓')

users=['小红','赵六','李四']
password= ['xiaohong','root','123']
user =[
    {'name':'小红','password':'xiaohong'},
    {'name':'赵六','password':'root'},
    {'name':'李四','password':'123'}
    ]