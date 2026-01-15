"""Special Subsets

You are given an array a of size n.

Choose any subset S of indices.
Let T be the set of indices not chosen.

A subset S is called special if it satisfies:

For every j ∈ T:
sum(S) ≥ a[j]

Where sum(S) is the total sum of the chosen elements.

Your task is to count how many subsets S satisfy this condition.

📌 Follow-Up 1

Find the sum of sums of all special subsets.

📌 Follow-Up 2

Find the sum of products of all special subsets.
Return the answer mod 1e9+7.

How to solve it - Please answer


2 3 1 4 7 6 5

1 2 3 4 5 6 7

# """
from collections import defaultdict
arr = [2, 3, 1, 4, 7, 6, 5]

def get_dp_arr():
    dp = [[None for i in range(29)] for j in range(len(arr) + 1)]

    for i in range(len(arr) + 1):
        dp[i][0] = 1
    for i in range(1, 29):
        dp[0][i] = 0
    return dp

dp = get_dp_arr()

arr_list = []

# def recurse(elements, index, sum_want, curr_ans):
#     if sum_want == 0:
#         return 1
#     if index < 0 or sum_want < 0:
#         return 0
#
#     if dp[index][sum_want] is not None:
#         return dp[index][sum_want]
#     curr_ans.append(elements[index])
#     l = recurse(elements, index - 1, sum_want - elements[index], curr_ans)
#     curr_ans.pop()
#     r = recurse(elements, index-1, sum_want, curr_ans)
#
#     dp[index][sum_want] = l+r
#     return dp[index][sum_want]
#
#     ans = recurse(elements, len(elements)-1, max(elements), [])
#     print(ans)

def solve(elements):
    # we just need to figure out all subsets whose sum > max(elements)
    for i in range(1, len(arr)+1):
        for j in range(1, 29):
            dp[i][j] = dp[i-1][j]
            if j-arr[i-1]>=0:
                dp[i][j] += dp[i-1][j-arr[i-1]]

    count = 0
    for i in range(max(arr), 29):
        count+= dp[len(arr)][i]
        print(f"Total pairs for count: {i}", dp[len(arr)][i])

    return count




print(solve(arr))
print(dp)
print(arr_list)
"""
[1, 0, 1, 0, 0, None, 0, 0], 
[None, 0, 1, 1, None, None, 0, 0], 
[None, None, 1, 2, None, None, None, 0], 
[None, 0, 1, None, None, None, None, 2], 
[None, 0, 1, None, None, None, None, 3], 
[None, None, 1, None, None, None, None, 3], 
[None, None, None, None, None, None, None, 4], 
[None, None, None, None, None, None, None, None]]

"""






















# import sys
#
#
# def get_maxima_arrays(arr):
#     maxima = arr[0]
#     maxima_from_start = []
#     maxima_from_end = []
#
#     for i in range(len(arr)):
#         maxima = max(maxima, arr[i])
#         maxima_from_start.append(maxima)
#
#     maxima = arr[-1]
#     for i in range(len(arr) - 1, -1, -1):
#         maxima = max(maxima, arr[i])
#         maxima_from_end.append(maxima)
#
#     return maxima_from_start, maxima_from_end
#
#
# def count_of_subsets(arr):
#     maxima_from_start, maxima_from_end = get_maxima_arrays(arr)
#
#     def get_maximas(i, j):
#         left_max = -sys.maxsize
#         right_max = -sys.maxsize
#         if i > 0:
#             # print(i)
#             left_max = maxima_from_start[i-1]
#         if j<len(arr)-1:
#             print(j)
#             right_max = maxima_from_end[j+1]
#         return left_max, right_max
#
#     i = 0
#
#     curr_sum = 0
#     total_count = 0
#
#     for j in range(len(arr)):
#         curr_sum+=arr[j]
#         left_max, right_max = get_maximas(i, j)
#
#         while curr_sum >= left_max and curr_sum >= right_max and i<j:
#             total_count += len(arr) - j
#             i+=1
#             left_max, right_max = get_maximas(i, j)
#
#     return total_count
#
#
#
# arr = [2, 3, 1, 4, 7, 6, 5]
#
# print(count_of_subsets(arr))
#
#
#
