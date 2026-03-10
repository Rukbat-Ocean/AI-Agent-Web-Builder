使用说明：

1. 明确核心三要素
与 Agent 对话时，始终围绕以下三个核心要素提供信息。你可以一次性说完，也可以分步提供：

新接口的 URL 地址（如 /game_stats 或 /match_history）

需要实现的功能描述（如“展示玩家战绩列表”或“录入新比赛数据”）

涉及的数据库模型字段及含义（如“需要 kill, death, assist 三个整数类型的字段，以及 match_id 文本字段”）

2. 典型的沟通工作流

单轮直接生成（推荐）：

输入：“新增一个 /hero_list 接口，功能是展示所有英雄及胜率。数据库表需要 hero_name (文本), win_rate (浮点数), pick_rate (浮点数)。请生成代码。”

多轮引导生成：

输入：“我要加个比赛记录页面，URL 是 /matches。”

Agent 响应：“收到 URL /matches。请问这个页面需要实现什么功能？需要哪些数据库字段？”

输入：“功能是展示近期对战记录。字段包含 match_id (文本), duration (整数), result (文本)。”

3. 实用指令

输入 reset：清空当前对话记忆。如果 Agent 逻辑混乱，或者你想开始一个全新的接口开发，执行此命令以避免上下文污染。

输入 quit 或 exit：结束脚本运行。

如何观察并使用输出结果
当 Agent 认为信息收集完毕时，它会在控制台输出包含 Markdown 格式的三段代码块。你需要进行以下手动集成操作：

1. 处理 db.py 增量代码

提取建表语句：找到 CREATE TABLE 相关的 SQL 语句，将其手动复制到项目根目录 db.py 的 create_table 方法内。

提取操作方法：找到新生成的增删改查 Python 函数（如 add_hero、get_heroes），将其复制到 EngineDatabase 类的末尾。

2. 处理 main.py 增量代码

检查鉴权逻辑：确认生成的 @app.route 函数内部是否正确包含了 current_perms 相关的 403 权限拦截逻辑。

集成路由：将整个路由函数复制到 main.py 文件中现有路由的下方。

分配权限：代码生成后，你需要以 admin 身份登录你的 db_toy_model 系统，在“管理后台”的“角色-权限矩阵”中，为相应的角色手动开启这个新 URL 的权限，否则任何人访问都会返回 403 错误。

3. 处理 templates 前端代码

创建文件：在 templates/ 目录下创建一个与路由同名的新 .html 文件（例如 hero_list.html）。

粘贴代码：将 Agent 生成的 HTML 代码粘贴进去，确认其中包含了 {{ url_for('static', filename='css/style.css') }} 样式引入和 Jinja2 模板变量（如 {{ username }}）。








example：
[你]：准备加个新功能，URL地址是 /proposals，用于管理软件创新大赛的项目提案。功能包含展示提案列表和提交新提案。

[Agent]：收到。URL为 /proposals，功能为展示和提交项目提案。请问该数据表需要包含哪些核心字段及其数据类型？

[你]：字段包括 title (文本，项目名称)，leader (文本，负责人)，description (文本，项目描述)。

[Agent]：好的，要素已收集完毕。以下是为了实现 /proposals 接口生成的增量代码，请将其分别复制到对应文件中：