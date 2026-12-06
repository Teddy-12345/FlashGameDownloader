# 将上游交互错误转换为无界面的结构化异常。
class Errors:
    @staticmethod
    def showerror(title, text):
        raise ValueError(text)

    showwarning = showerror

messagebox = Errors()
