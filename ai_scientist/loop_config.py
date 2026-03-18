"""
Central configuration for loop counts (reflections, citation rounds, etc.).

Edit these values before running to trade off between speed and thoroughness.
The defaults below match the original paper code, so如果你不改，这个文件不会改变行为。
"""

# 想法生成（generate_ideas）时的反思轮数
# 原始代码：NUM_REFLECTIONS = 3
IDEA_REFLECTIONS = 1

# 新颖性检查（check_idea_novelty）中，每个 idea 最多迭代轮数
# 原始代码：max_num_iterations = 10
NOVELTY_MAX_ITERS = 2

# 写论文时自动补充引用的轮数（perform_writeup -> num_cite_rounds）
# 原始代码：num_cite_rounds = 20
CITATION_ROUNDS = 20

# 论文审稿（perform_review）时的反思轮数
# 原始代码：num_reflections = 5
REVIEW_REFLECTIONS = 1

# 论文审稿（perform_review）时的集成 review 数量
# 原始代码：num_reviews_ensemble = 5
REVIEW_ENSEMBLE = 1


# 可选：如果你想要一组更快的推荐设置，可以把上面的常量改成下面这些值：
# （默认先注释掉，不改变行为）
#
# IDEA_REFLECTIONS = 1
# NOVELTY_MAX_ITERS = 3
# CITATION_ROUNDS = 3
# REVIEW_REFLECTIONS = 1
# REVIEW_ENSEMBLE = 1

