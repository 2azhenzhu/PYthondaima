import tabulate
import csv
# 准备数据
data = [
    ["ranges", "condition"],
    ["<18.5", "underweight"],
    ["18.5 - 24.9", "normal"],
    ["24.9 - 29.9", "overweight"],
    ["29.9 - 34.9", "obese (Class I)"],
    ["34.9 - 39.9", "obese (Class II)"],
    ["39.9<", "obese (Class III)"]
]
# 写入文件，注意指定 newline='' 防止产生空行，encoding 设为 utf-8
with open('bmi.csv', mode='w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerows(data)
print("bmi.csv 文件已成功生成！")
def reference_chart():
    """
   这是一个用于为用户生成BMI数据表格的函数，需要一个名为’bmi.csv'的CSV文件
   以及两个库：'csv'和'tabulate'。
   它不会接受任何参数，也不会返回任何内容。
    """
    list2 = []
    with open("bmi.csv") as file1:
        list1 = csv.reader(file1)
        for line in list1:
            list2.append(line)
        print("Here You can take the reference chart \n")
        print(tabulate.tabulate(list2[1:], headers=list2[0], tablefmt="fancy_grid"))






































