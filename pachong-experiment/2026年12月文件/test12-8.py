# users=['小红','赵六','李四']
# password= ['xiaohong','root','123']
users ={
    '小红':{'name':'小红','password':'xiaohong','status':True},
    '赵六':{'name':'赵六','password':'root','status':True},
    '李四':{'name':'李四','password':'123','status':False},
    '李时光':{'name':'李时光','password':'123','status':False},
    }       #通过字典来实现通过key来判断字典里面是否有这个用户，信息---->方法二的原理   //方法一是通过遍历列表来实现信息的查找[]
# not_allowed=['jack']
print(users)
# flag=False    #标注函数
for j in range(3):
    user = input('请输入你的用户名：')
    if user  in  users:
        pwd = input('请输入你的密码：')
    else:
        print("用户不存在，请先注册！")
        continue
    if user in users and pwd==users[user]['password'] and users[user]['status']:
        print('登陆成功')
        break
    elif user in users and not users[user]['status']:
        print('账号失效，请联系管理员！')
    elif user in users and pwd!=users[user]['password']:
        print('密码输入错误，请重试！')
    else:
        print('用户不存在，请先注册！')
    #方法一
    # for i in users:
    #     if user== i['name']:
    #         pwd = input('请输入你的密码：')
    #         if pwd == i['password']:
    #             if i['status']==True:
    #                 print('登陆成功')
    #                 flag=True
    #                 break
    #             else:
    #                 print('账号失效，请联系管理员！')
    #         else:
    #             print('密码输入错误，请重试！')
    #         break
    #     else:
    #         print('用户不存在，请先注册！')
    #         break
    # if  flag==True:
    #      break
