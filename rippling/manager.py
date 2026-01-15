"""
I was given 2 arrays - managers and reportees where managers[i] was the manager of reportee[i]
with the constraint 1 <= managers[i], reportees[i] <= n. CEO or head of the company was always represented
with 1. I had to find the level of the fartheset employee from the CEO. So, I had to basically
find the height of the org tree. I did it within 30 mins. All the test cases given by the interviewer passed.
They looked pretty satisfied.
Then came a follow-up question - the CEO wants the org tree not to go beyond a height h for organizational efficiency
i.e any employee beyond a level h would report directly to the CEO and the subordinates in that subtree would remain
as in the original tree. I had to implement this optimally such that the number of reportees to the CEO remain minimized,
 while also keeping the overall height within h.

Within the time left, I had to discuss and implement the solution. I was able to implement a greedy approach and the interviewer looked pretty happy and I hoped for a positive feedback.
"""
from collections import defaultdict, deque

managers = [1, 2, 3, 3, 4, 5, 4]
reportees = [2, 3, 4, 4, 5, 6, 7]

graph = defaultdict(list)

for i in range(len(managers)):
    graph[managers[i]].append(reportees[i])


def get_max_depth(graph):
    queue = deque()
    queue.append(1)
    max_depth = 1

    vis = {1: True}

    while queue:
        latest = queue.popleft()
        max_depth = max(max_depth, latest)

        for reportee in graph.get(latest, []):
            if not vis.get(reportee):
                queue.append(reportee)
                vis[reportee] = True

    return max_depth


def shift_graph(max_height):
    queue = deque()
    queue.append((1, 1))

    vis = {1: True}

    while queue:
        root, height = queue.popleft()

        for reportee in graph[root]:
            if vis.get(reportee):
                continue

            if height == max_height:
                # this reportee has to report to 1
                graph[1].append(reportee)
                queue.append((reportee, 2))
                continue

            queue.append((reportee, height+1))

        if height == max_height:
            graph.pop(root)


print(graph)
print(get_max_depth(graph))
shift_graph(3)
print(graph)
print(get_max_depth(graph))





