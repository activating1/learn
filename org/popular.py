from collections import defaultdict

stream = [(1,1), (1,1), (1,1), (2,-1), (1, -1), (1,-1), (1,-1),(3,1), (2,-1), (1,-1), (1,1), (1,1)]
stream2 = [(1, -1), (2, 1)]
stream3 = [(1, -1), (2, -1), (3, -1)]
stream4 = [(5, -1), (5, -1), (5, 1), (5, 1), (5, 1)]

class PopularPost:
    def __init__(self):
        self.posts = defaultdict(int)
        self.popularity_count = defaultdict(list)
        self.most_popular_post_id = -1

    def adjust_popularity_count_list(self, older_popularity,  post_id_to_move, interaction):
        older_popularity_posts = self.popularity_count[older_popularity]
        if post_id_to_move in older_popularity_posts:
            older_popularity_posts.remove(post_id_to_move)
        self.popularity_count[older_popularity+interaction].append(post_id_to_move)

    def find_next_popular_post_from_list(self, post_list, post_id):
        for post in post_list:
            if post != post_id:
                return post

    def update_post(self, post_id, interaction):
        if self.most_popular_post_id is None:
            self.posts[post_id]=interaction
            self.popularity_count[interaction].append(post_id)
            self.most_popular_post_id=post_id if interaction == 1 else -1
            return

        older_popularity = self.posts[post_id]
        self.posts[post_id]+=interaction
        most_popular_post_so_far_count = self.posts[self.most_popular_post_id]

        if post_id == self.most_popular_post_id:
            # if post id is same as most popular one, than if interaction was positive then it will remain popular
            # if interaction was -ve, then check self.posts[most_popular_post_so_far_count] agar ye count ==1, to we will have to calculate max again
            # else >1 to ignore and make 2nd post id from the list as most popuklar one.
            self.adjust_popularity_count_list(older_popularity, post_id, interaction)
            # agar interaction negative to most popular_post id badalni hai
            if interaction == -1:
                older_popularity_posts = self.popularity_count[older_popularity]
                if len(older_popularity_posts)>0:
                    self.most_popular_post_id = older_popularity_posts[0]
                else:
                    self._recompute_the_maxima()
                    pass

        else:
            self.adjust_popularity_count_list(older_popularity, post_id, interaction)
            #agar interaction positive hoga to compare karna padega ki wo most_popular_post_so_far_count se bada to nahi hai agar hai toh wo most popular ban jaega
            if interaction == 1:
                new_popularity_of_post = self.posts[post_id]
                if new_popularity_of_post>most_popular_post_so_far_count:
                    self.most_popular_post_id = post_id

    def _recompute_the_maxima(self):
        max_val= 0
        for key, val in self.posts.items():
            if val > max_val:
                self.most_popular_post_id=key
                max_val=val
        if max_val == 0:
            self.most_popular_post_id = -1
            
    def show_popular_post(self, stream):
        for item in stream:
            self.update_post(post_id=item[0], interaction=item[1])
            print("Added", item)
            print("Most Popular post: ", self.most_popular_post_id)
            print(self.posts)


PopularPost().show_popular_post(stream)
print("_"*100)
PopularPost().show_popular_post(stream2)
print("_"*100)
PopularPost().show_popular_post(stream3)
print("_"*100)
PopularPost().show_popular_post(stream4)
