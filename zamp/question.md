Minimum possible Max Trade Value


You are a trading algorithm developer at a fintech firm. You’re given the below scenarios and you have to develop an algorithm that runs in the minimum time possible.  You have to do a set of n trades for a given day and each of them incurs some cost i.e. costi. There is also an option where you are given a budget D discount which you can use to reduce the cost of trades. This D is for a whole day and can be used for any trades. You need to come up with an algorithm that determines the minimum possible maximum trade cost that you can achieve for the given set of trades using the discount budget. 

For example you are given 4 trades for a day with each costing [10,20,29,40] and a discount budget of 35. Now your algorithm must give the output as 18. 

Cost for First trade : 10
Cost for Second trade : 20 becomes 18 (2 of 35 used here. Remaining 33)
Cost for third Trade: 29 becomes 18 (11 of 33 units used here. Remaining 22)
Cost for the last trade : 40 becomes 18 (22 of 22 used. Remaining 0)

Input Format : 
	Costs : An array of length n where costs[i] is the cost of ith trade.
D: The discount budget that you are given 

Output: 
M: the minimum possible max trade value that we can get. 

Sample Test Cases 
#1 
costs = [1, 10, 100, 1000, 10000]
D = 10800
Answer: 100


#2 
costs = [100, 200, 300, 400, 500, 600]
D = 1000
Answer: 200

#3
costs = [100,...... 1000 times]  # 1000 trades, each costing 100
D = 1000
Answer: 99


 [10,20,29,40], D= 35

Left = 0, right = 40
Mid = 25, discount_required = 19

Left = 

[10,20,29,40], D= 100

Left = 0, right = 40




def discount_needed(arr1, minima_value):
   diff = 0

   for item in arr1:
       if item > minima_value:
           diff += item - minima_value

   return diff


def find_lowest_maxima(arr, D):
   low = 0
   high = max(arr)

   while low < high:
       mid = int((low+high)/2)
       discount_required = discount_needed(arr, mid)
       if discount_required > D:
           low = mid+1
       elif discount_required<D:
           high = mid
       else:
           return mid

   return high

print(find_lowest_maxima(arr = [10, 20, 29, 40], D=35))
print(find_lowest_maxima(arr = [1, 10, 100, 1000, 10000], D = 10800))
print(find_lowest_maxima(arr = [100, 200, 300, 400, 500, 600],D = 1000))
print(find_lowest_maxima(arr = [100]*1000,D = 1000))





Phrase Search in Documents


Problem Statement:

Imagine you're developing a feature for a platform that manages over documents, each uniquely identified and containing textual content. 

Your task is to implement a search function that efficiently finds all documents containing a given phrase, considering both performance and accuracy.

Sample Cases:
* Input 1: search("cloud")
    * Expected Output: [1, 2, 3]
* Input 2: search("cloud monitoring")
    * Expected Output: [2]
* Input 3: search("Cloud computing is")
    * Expected Output: [1, 3]
Documents Example:
* DocId: 1, Text: "Cloud computing is the on-demand availability of computer system resources."
* DocId: 2, Text: "One integrated service for metrics, uptime, cloud monitoring, dashboards, and alerts reduces time spent navigating between systems."
* DocId: 3, Text: "Monitor entire cloud infrastructure, whether in the cloud computing is or in virtualized data centers."


"cloud" : ["doc1_{index}", doc2_{index}...]

: {"doc1": [index1, index2...], "doc2": [index1, index2]}



"monitoring" : ["doc1_{index}", "doc2_{index}"]


"cloud monitoring" -> computing all indexes for cloud and for monitoring

# for all the unique docs ->
#



Design Question: Design a System like Zapier

