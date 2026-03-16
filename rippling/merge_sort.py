import sys

def find_median(arr1, arr2):
    if len(arr1) > len(arr2):
        return find_median(arr2, arr1)

    len_arr1 = len(arr1)
    len_arr2 = len(arr2)

    elements_till_median = int((len_arr1 + len_arr2)/2)

    start = 0
    end = len_arr1

    while start <= end:
        elements_in_first_arr = int((start + end)/2)
        elements_in_second_arr = elements_till_median - elements_in_first_arr
        # arr 1 will at least have 1 element picked
        arr1_curr_element = arr1[elements_in_first_arr - 1] if elements_in_first_arr > 0 else -sys.maxsize
        arr2_curr_element = arr2[elements_in_second_arr - 1] if elements_in_second_arr > 0 else -sys.maxsize
        arr1_next_element = arr1[elements_in_first_arr] if elements_in_first_arr < len(arr1) else sys.maxsize
        arr2_next_element = arr2[elements_in_second_arr] if elements_in_second_arr < len(arr2) else sys.maxsize

        if arr1_curr_element > arr2_next_element:
            end = elements_in_first_arr - 1
        elif arr2_curr_element > arr1_next_element:
            start = elements_in_first_arr + 1
        else:
            if (len_arr1 + len_arr2) % 2 == 0:
                return (max(arr1_curr_element, arr2_curr_element) + min(arr1_next_element, arr2_next_element))/2
            else:
                return min(arr1_next_element, arr2_next_element)





#
#
# arr1 = [3, 7, 9, 10]
# arr2 = [1, 2, 8]
#
# print(find_median(arr1, arr2))
# arr1 = [3,7, 9,10]
# arr2 = [1, 2, 8, 9]
# print(find_median(arr1, arr2))
#
# arr1 = [3]
# arr2 = [1, 2, 8, 9]
# print(find_median(arr1, arr2))

arr1 = []
arr2 = [1, 2, 8, 9]
print(find_median(arr1, arr2))

arr1 = [2]
arr2 = [1]
print(find_median(arr1, arr2))