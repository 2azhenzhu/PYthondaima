# print("这是test模块")
# # 变量
# name='张三'
# # 函数
# def funa():
#     print("这是test模块中的funa()")
# def funb():
#     print("这是test模块中的funb()")
print("这是block作为模块会显示的内容")
def test():
    print("你好")
if __name__ == "__main__":      #被当作模块导入时，下面的代码不会被显示出来
    print("这是block作为模块不会显示的内容")
