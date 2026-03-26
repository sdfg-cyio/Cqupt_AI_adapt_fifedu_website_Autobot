import requests
import time
import random
import json
import re

# ================================================================
#                    全自动满分刷课机 v2.0
#              适用于 adapt.fifedu.com AI学习系统的AI解决方案
#                   Gemini3.1pro和Claude opus4.6巨献
# ================================================================

# ======================== 配置区 ================================

# 【必填】从 F12 截图中复制你的 Cookie
# 注意：Cookie 有有效期！如果脚本报错"获取目录失败"，说明过期了，
# 需要重新在浏览器里登录网站，然后从 F12 里复制新的 Cookie 粘贴到这里
print("=" * 65)
print("        AI学习系统全自动刷题机器（马哲）")
print("=" * 65)
print()
print("📋 如何获取 Cookie：")
print("   1. 在浏览器中打开 adapt.fifedu.com 并登录")
print("   2. 按 F12 打开开发者工具")
print("   3. 点击 Network（网络）标签")
print("   4. 随便点一下网页，点开任意一个请求")
print("   5. 在 Request Headers 里找到 Cookie 一行")
print("   6. 复制 Cookie 后面的完整内容粘贴到这里")
print()
COOKIE = input("🔑 请输入您的 Cookie: ").strip()

if not COOKIE:
    print("❌ Cookie 不能为空！程序退出。")
    exit()

print(f"✅ Cookie 已接收（长度: {len(COOKIE)} 字符）")
print()

HEADERS = {
    "Cookie": COOKIE,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36 Edg/146.0.0.0",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
    "Cache-Control": "no-cache",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "Content-Type": "application/json",
}

# 【必填】你的课程 ID，目前为马哲
COURSE_ID = "56e639df41224bc1b40b64690bab4a87"

# 【可调】答题间隔时间（秒），模拟人类思考速度
MIN_DELAY = 0.2
MAX_DELAY = 0.5

# 【可调】章节之间的休息时间（秒）
CHAPTER_DELAY = 2

# 【可选】是否只刷未完成的章节（True = 只刷未完成，False = 全部重刷）
ONLY_UNFINISHED = True

# 【可调】从第几章开始刷？（0=导论, 1=第一章, 2=第二章, 3=第三章...）
START_CHAPTER = 0

# 【可调】刷几章？（None = 从起点一直刷到最后一章）
CHAPTER_COUNT = None # 只刷2章（第三章 + 第四章）

# ================================================================

BASE_URL = "https://adapt.fifedu.com/adapt-web"


# ======================== 工具函数 ================================

def human_delay():
    """模拟人类的随机思考时间"""
    delay = random.uniform(MIN_DELAY, MAX_DELAY)
    print(f"      ⏳ 模拟思考 {delay:.1f} 秒...")
    time.sleep(delay)


def clean_html(html_text):
    """去掉 HTML 标签，只保留纯文字"""
    if not html_text:
        return "无标题"
    clean = re.sub(r'<[^>]+>', '', html_text)
    return clean.strip()


def index_to_letter(index_list):
    """将数字索引列表转换为 ABCD 字母，方便人类阅读"""
    return [chr(65 + idx) for idx in index_list]


def safe_request(method, url, max_retries=3, **kwargs):
    """
    带重试机制的安全请求函数
    如果网络波动或服务器临时抽风，会自动重试
    """
    for attempt in range(max_retries):
        try:
            if method == "GET":
                res = requests.get(url, headers=HEADERS, timeout=15, **kwargs)
            else:
                res = requests.post(url, headers=HEADERS, timeout=15, **kwargs)

            # 检查是否被重定向到登录页面
            if "login" in res.url or "<form" in res.text[:200]:
                print("\n❌ Cookie 已过期！请重新登录网站并更新 Cookie！")
                print("   操作步骤：")
                print("   1. 在浏览器中重新登录 adapt.fifedu.com")
                print("   2. 按 F12 -> Network -> 随便点一个请求")
                print("   3. 复制 Request Headers 里的 Cookie 值")
                print("   4. 粘贴到代码中的 COOKIE 变量里")
                return None

            return res.json()

        except requests.exceptions.Timeout:
            print(f"      ⚠️ 请求超时，第 {attempt + 1}/{max_retries} 次重试...")
            time.sleep(3)
        except requests.exceptions.ConnectionError:
            print(f"      ⚠️ 网络连接失败，第 {attempt + 1}/{max_retries} 次重试...")
            time.sleep(5)
        except json.JSONDecodeError:
            print(f"      ⚠️ 服务器返回了非 JSON 数据（可能是 Cookie 过期），第 {attempt + 1}/{max_retries} 次重试...")
            time.sleep(3)

    print("      ❌ 多次重试后仍然失败，跳过此请求。")
    return None


# ======================== 核心业务函数 ================================

def get_chapter_tree():
    """
    获取全书章节目录树
    接口：newCourseChapterList
    """
    url = f"{BASE_URL}/courseApi/newCourseChapterList?courseId={COURSE_ID}"
    print("\n📚 正在获取全书章节目录...")

    data = safe_request("GET", url)

    if not data or data.get("status") != 1:
        print("❌ 获取目录失败！")
        if data:
            print(f"   服务器消息: {data.get('message', '未知错误')}")
        return None

    target = data["data"].get("targetNumber", "?")
    studied = data["data"].get("studiedNumber", "?")
    print(f"✅ 目录获取成功！全书目标: {target} 个知识点，已完成: {studied} 个")

    return data["data"]["courseChapterDtoList"]


def find_leaf_chapters(nodes, parent_path=""):
    """
    递归遍历章节树，找出所有叶子节点（最小的、真正包含练习题的小节）
    """
    leaves = []
    for node in nodes:
        name = node.get("chapterName", "未知")
        current_path = f"{parent_path} > {name}" if parent_path else name

        children = node.get("children")
        if children and len(children) > 0:
            # 还有子节点，继续递归往下钻
            leaves.extend(find_leaf_chapters(children, current_path))
        else:
            # 叶子节点：没有子节点了
            activity_count = node.get("activityCount", 0) or 0
            studied = node.get("studiedNumber", 0) or 0
            target = node.get("targetNumber", 0) or 0

            if activity_count > 0:
                is_finished = (studied >= target and target > 0)
                leaves.append({
                    "chapterName": name,
                    "chapterId": node["chapterId"],
                    "path": current_path,
                    "activityCount": activity_count,
                    "studied": studied,
                    "target": target,
                    "finished": is_finished
                })
    return leaves


def get_activities(chapter_id):
    """
    获取某个小节下的所有练习活动
    接口：getActivityListByChapter
    """
    url = (f"{BASE_URL}/courseApi/getActivityListByChapter?"
           f"courseId={COURSE_ID}&chapterId={chapter_id}&type=1")

    data = safe_request("GET", url)

    if not data or data.get("status") != 1 or not data.get("data"):
        return []

    return data["data"]


def get_batch_no(activity_id, chapter_id):
    """
    获取答题入场券（batchNo）
    接口：getBatchNo（你最新发现的专用接口！）
    """
    url = (f"{BASE_URL}/activityApi/getBatchNo?"
           f"courseId={COURSE_ID}&activityId={activity_id}"
           f"&chapterId={chapter_id}&vertexId=")

    data = safe_request("GET", url)

    if not data or data.get("status") != 1 or not data.get("data"):
        print("      ⚠️ 获取 batchNo 失败")
        return None

    return data["data"]  # 直接返回字符串 "batchNo10230..."


def get_next_question(activity_id, batch_no, last_question_id=""):
    url = (f"{BASE_URL}/questionApi/next?"
           f"activityId={activity_id}&courseId={COURSE_ID}"
           f"&batchNo={batch_no}&questionId={last_question_id}"
           f"&ifForce=0&type=2")

    # 🔍 调试：打印我们实际发出的 URL
    print(f"\n      🔍 [DEBUG] GET: {url}")

    data = safe_request("GET", url)

    # 🔍 调试：打印服务器的完整返回
    print(f"      🔍 [DEBUG] next返回: {json.dumps(data, ensure_ascii=False, indent=2)[:300]}")

    if not data or data.get("status") != 1 or not data.get("data"):
        return None

    return data["data"]


def submit_answer(activity_id, batch_no, question_id, user_answer):
    url = f"{BASE_URL}/questionApi/check"
    payload = {
        "activityId": activity_id,
        "courseId": COURSE_ID,
        "batchNo": batch_no,
        "userAnswerJson": {
            "questionId": question_id,
            "userAnswer": user_answer
        }
    }

    # 🔍 调试：打印我们实际发出的 payload
    print(f"      🔍 [DEBUG] POST check payload: {json.dumps(payload, ensure_ascii=False)}")

    data = safe_request("POST", url, json=payload)

    # 🔍 调试：打印 check 的完整返回
    print(f"      🔍 [DEBUG] check返回: {json.dumps(data, ensure_ascii=False, indent=2)}")

    return data


def get_evaluation_report(activity_id, batch_no):
    """
    获取本次练习的评估报告（答题结束后调用）
    接口：activityApi/getEvaluationReport
    """
    url = (f"{BASE_URL}/activityApi/getEvaluationReport?"
           f"courseId={COURSE_ID}&activityId={activity_id}"
           f"&batchNo={batch_no}")

    data = safe_request("GET", url)

    if not data or data.get("status") != 1 or not data.get("data"):
        print("      ⚠️ 评估报告获取失败（不影响答题结果）")
        return None

    return data["data"]


def solve_one_activity(activity_id, activity_name, chapter_id):
    print(f"\n   🎮 开始练习: {activity_name}")

    batch_no = get_batch_no(activity_id, chapter_id)
    if not batch_no:
        print("      ❌ 无法获取入场券，跳过此活动")
        return 0, 0

    print(f"      🎫 入场券: {batch_no}")

    question_count = 0
    correct_count = 0
    current_q_id = ""  # 第一次为空，之后用 nextQuestionId 推进

    while True:
        # ════════════════════════════════
        # 获取题目
        # ════════════════════════════════
        q_data = get_next_question(activity_id, batch_no, current_q_id)

        # 结束条件1：服务器返回空数据
        if not q_data:
            print(f"\n      📋 本活动结束（服务器返回空）！共 {question_count} 题，正确 {correct_count} 题")
            break

        # 结束条件2：服务器返回 questionId="-1" 的特殊结束标记
        if q_data.get("questionId") == "-1":
            print(f"\n      📋 本活动结束（收到结束标记）！共 {question_count} 题，正确 {correct_count} 题")
            break

        # ════════════════════════════════
        # 解析题目
        # ════════════════════════════════
        question_count += 1
        q_id = q_data["questionId"]
        q_type = q_data.get("qTypeName", "未知题型")
        q_title = clean_html(q_data.get("title", ""))
        options = q_data.get("answerOptionArray", []) or []

        # 安全提取答案（防止 answerArray 为 null 导致崩溃）
        answer_raw = q_data.get("answerArray") or []
        if not answer_raw:
            print(f"      ⚠️ 第 {question_count} 题没有答案数据，跳过")
            break

        correct_answer = [int(ans) for ans in answer_raw]
        answer_letters = index_to_letter(correct_answer)

        # 打印题目
        display_title = q_title[:60] + ("..." if len(q_title) > 60 else "")
        print(f"\n      📝 第 {question_count} 题 [{q_type}]")
        print(f"         题目: {display_title}")
        for idx, opt in enumerate(options):
            marker = " ✓" if idx in correct_answer else ""
            print(f"         {chr(65 + idx)}. {clean_html(opt)}{marker}")
        print(f"         🔑 正确答案: {', '.join(answer_letters)}")

        # ════════════════════════════════
        # 模拟思考 + 提交答案
        # ════════════════════════════════
        human_delay()

        check_res = submit_answer(activity_id, batch_no, q_id, correct_answer)

        if not check_res:
            print("         ❌ 提交请求失败，终止本活动")
            break

        if check_res.get("status") != 1:
            print(f"         ❌ 提交失败: {check_res.get('message', '未知错误')}")
            break

        # ════════════════════════════════
        # 处理提交结果
        # ════════════════════════════════
        result_data = check_res.get("data", {}) or {}
        result_list = result_data.get("resultList", []) or []

        if result_list and result_list[0].get("result") == 1:
            print("         ✅ 回答正确！")
            correct_count += 1
        else:
            print(f"         ⚠️ 结果异常: {result_list}")

        # ════════════════════════════════
        # 推进到下一题（核心！）
        # ════════════════════════════════
        next_q_id = result_data.get("nextQuestionId", "")

        if next_q_id == "-1" or not next_q_id:
            # check 返回 -1，说明这是最后一题，直接结束，不再请求 next！
            print(f"\n      📋 已是最后一题，本活动正常结束！")

            # 获取评估报告
            print("      📊 正在获取评估报告...")
            time.sleep(1)
            report = get_evaluation_report(activity_id, batch_no)
            if report:
                total = report.get("totalQuestionNumber", "?")
                correct = report.get("correctQuestionNumber", "?")
                mastery = report.get("masteryDegree", "?")
                improve = report.get("improvementRate", "?")
                knowledge_list = report.get("knowledgeMasterDtoList", []) or []
                remark = report.get("remark", "")

                print(f"      ┌─────────────────────────────────────")
                print(f"      │  🏆 本次练习评估报告")
                print(f"      │  总题数:     {total} 题")
                print(f"      │  正确题数:   {correct} 题")
                try:
                    rate = int(correct) / int(total) * 100
                    print(f"      │  正确率:     {rate:.0f}%")
                except:
                    pass
                print(f"      │  知识掌握度: {mastery}%")
                print(f"      │  提升幅度:   {improve}%")
                if knowledge_list:
                    print(f"      │  知识点详情:")
                    for k in knowledge_list:
                        last = k.get("lastMaster", 0)
                        curr = k.get("currentMaster", 0)
                        arrow = "↑" if curr > last else ("↓" if curr < last else "→")
                        print(
                            f"      │    {arrow} {k.get('knowledgeName', '')}: {last}% → {curr}% [{k.get('masteryType', '')}]")
                if remark:
                    remark_lines = [remark[i:i + 28] for i in range(0, len(remark), 28)]
                    print(f"      │  💬 系统评语:")
                    for line in remark_lines:
                        print(f"      │     {line}")
                print(f"      └─────────────────────────────────────")

            print(f"      最终战绩: {correct_count}/{question_count} 正确")
            break
        else:
            # 用 nextQuestionId 推进，不用 q_id！
            current_q_id = next_q_id

    return question_count, correct_count


# ======================== 主函数 ================================

def main():
    # ========== 第一步：获取全书目录 ==========
    chapter_tree = get_chapter_tree()
    if not chapter_tree:
        print("\n💀 无法继续，请检查 Cookie 是否正确！")
        return

    # ========== 第二步：解析目录，找出所有有题的小节 ==========
    total_chapters = len(chapter_tree)
    print(f"\n📖 全书共 {total_chapters} 个大章节:")
    for idx, ch in enumerate(chapter_tree):
        marker = "  👉" if idx == START_CHAPTER else "    "
        print(f"  {marker} [{idx}] {ch['chapterName']}")

    # 计算结束位置
    if CHAPTER_COUNT is not None:
        end_chapter = START_CHAPTER + CHAPTER_COUNT
    else:
        end_chapter = total_chapters

    # 安全检查
    if START_CHAPTER >= total_chapters:
        print(f"\n❌ START_CHAPTER={START_CHAPTER} 超出范围（最大 {total_chapters - 1}）")
        return

    selected_chapters = chapter_tree[START_CHAPTER:end_chapter]
    selected_names = [ch["chapterName"] for ch in selected_chapters]

    print(f"\n🎯 本次刷课范围: {' + '.join(selected_names)}")

    all_leaves = find_leaf_chapters(selected_chapters)

    if ONLY_UNFINISHED:
        targets = [ch for ch in all_leaves if not ch["finished"]]
    else:
        targets = [ch for ch in all_leaves]

    finished_count = len([ch for ch in all_leaves if ch["finished"]])

    print(f"\n📊 全书统计:")
    print(f"   有练习的小节总数: {len(all_leaves)}")
    print(f"   已完成: {finished_count}")
    print(f"   待攻克: {len(targets)}")

    if not targets:
        print("\n🎉🎉🎉 全书已经 100% 完成！你已经是满分学霸了！")
        return

    # 打印待完成列表
    print(f"\n{'─' * 65}")
    print("📋 待完成章节:")
    for i, ch in enumerate(targets, 1):
        progress = f"{ch['studied']}/{ch['target']}"
        print(f"   {i:3d}. [{progress:>5s}] {ch['path']}")
    print(f"{'─' * 65}")

    # 确认开始
    print(f"\n⚠️  即将开始自动答题，预计每题耗时 {MIN_DELAY}~{MAX_DELAY} 秒")
    confirm = input("   输入 y 开始，输入其他任意键取消: ").strip().lower()
    if confirm != 'y':
        print("已取消。再见！")
        return

    # ========== 第三步：逐章逐节自动答题 ==========
    total_questions = 0
    total_correct = 0
    success_chapters = 0

    for i, chapter in enumerate(targets, 1):
        print(f"\n{'=' * 65}")
        print(f"🎯 [{i}/{len(targets)}] {chapter['path']}")
        print(f"   进度: {chapter['studied']}/{chapter['target']}")
        print(f"{'=' * 65}")

        # 获取该小节的练习活动
        activities = get_activities(chapter["chapterId"])

        if not activities:
            print("   ⏭️ 跳过：未找到练习活动")
            continue

        chapter_q = 0
        chapter_c = 0

        for activity in activities:
            act_id = activity["activityId"]
            act_name = activity.get("activityName", "未知活动")
            completion = activity.get("completionStatus", 0)

            # 如果只刷未完成的，跳过已完成的活动
            if ONLY_UNFINISHED and completion == 1:
                print(f"\n   ⏭️ 跳过已完成: {act_name}")
                continue

            q_count, c_count = solve_one_activity(
                act_id, act_name, chapter["chapterId"]
            )
            chapter_q += q_count
            chapter_c += c_count

        if chapter_q > 0:
            success_chapters += 1
            rate = (chapter_c / chapter_q * 100) if chapter_q > 0 else 0
            print(f"\n   📊 本章战报: {chapter_c}/{chapter_q} 正确率 {rate:.0f}%")

        total_questions += chapter_q
        total_correct += chapter_c

        # 章节之间休息
        if i < len(targets):
            print(f"\n   💤 章节间休息 {CHAPTER_DELAY} 秒...")
            time.sleep(CHAPTER_DELAY)

    # ========== 最终战报 ==========
    print(f"\n{'=' * 65}")
    print(f"🏆 全部任务完成！")
    print(f"{'=' * 65}")
    print(f"   攻克章节数: {success_chapters}")
    print(f"   总答题数:   {total_questions}")
    print(f"   正确数:     {total_correct}")
    if total_questions > 0:
        final_rate = total_correct / total_questions * 100
        print(f"   总正确率:   {final_rate:.1f}%")
    print(f"{'=' * 65}")
    print("   🎓 恭喜你成为满分学霸！现在可以去打游戏了！")
    print("\n✅ 程序已结束，按回车键退出...")
    input()

if __name__ == "__main__":
    main()
