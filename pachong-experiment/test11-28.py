# 闭包
# 第二种调用方法
# so = outer()
# so()

# def outer(m):
#     n=20
#     def inner(o):
#         print("计算结果：",m+n+o)
#     return inner    #返回函数名，而不是inner（），因为inner函数里面参数比较多时或者受到限制时，写法不太规范
# outer(10)()
# ot=outer(15)
# ot(10)

# 函数的引用
# def funa():
#     print("hello")
# print(funa)
# print(id(funa()))
# a=1
# print(a)
# print(id(a))
# a=2     #修改a。生成了新的值，重新赋值给变量a
# print(id(a))        #内存地址发生变化，因为值也发生了变化

def test():
    print("test")
test()