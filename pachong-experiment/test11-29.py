# 闭包：每次开启内函数都在使用同一份闭包变量
# def otuer(m):
#     print("otuer函数中的值：",m)
#     def inner(n):
#         print("inner()函数中的值",n)
#         return n+m
#     return inner
# ot=otuer(10)        #调用外函数，给outer()传值
# ot(20)      #调用内函给，inner()传值
# print(ot(20))
# 第二次调用内函数
# print(ot(50))
#总结：使用闭包的过程中，一旦外函数被调用一次，返回了内函数的引用，虽然每次调用内函数，
# 会开启，但是闭包变量实际上只有一份，每次开启内函数都在使用同一份闭包变量
# 装饰器
# def test2():
#     print("发送信息")
# def test(fn):
#     print("test")
#     print("登录")
#     fn()  # 调用要传入的函数
# test(test2)
# 作用：在不改变原函数的情况下添加新的功能
