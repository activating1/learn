"""
Problem: Music Analytics System

Most Played Songs by Unique Users
add_song(songId)
play_song(userId, songId)
print_analytics()
Recently Played Unique Songs
print_recently_played(userId)
print_recently_played(userId, k)

"""
import sys
from collections import defaultdict
from pydantic import BaseModel
from bisect import bisect_right
from datetime import datetime

class Song(BaseModel):
    song_id: int


class UserPlays(BaseModel):
    user_id: int
    song: Song
    played_at: datetime


class Node:
    def __init__(self, play_count):
        self.song_list = []
        self.play_count = play_count
        self.next = None
        self.prev = None


class SongPopularityTracker:
    def __init__(self):
        self.song_to_popularity_node = {}
        self.head = Node(0)
        self.tail = Node(sys.maxsize)

        self.head.next = self.tail
        self.tail.prev = self.head

    def insert_a_new_node(self, head1, head2, node_to_insert):
        head1.next = node_to_insert
        node_to_insert.prev = head1
        node_to_insert.next = head2
        head2.prev = node_to_insert

    def remove_node_if_no_song_exist(self, node):
        if node == self.head:
            return

        if node.song_list:
            return

        prev_node = node.prev
        next_node = node.next
        prev_node.next = next_node
        next_node.prev = prev_node
        del node

    def get_or_create_a_node_next_to(self, curr_node: Node):
        curr_popularity = curr_node.play_count

        if curr_node.next.play_count == curr_popularity + 1:
            return curr_node.next

        node_to_add = Node(curr_popularity+1)
        self.insert_a_new_node(curr_node, curr_node.next, node_to_add)
        return node_to_add

    def increase_unique_count_of_a_song(self, song_id):
        curr_popularity_node = self.song_to_popularity_node.get(song_id) or self.head

        next_popularity_node = self.get_or_create_a_node_next_to(curr_popularity_node)
        next_popularity_node.song_list.append(song_id)
        self.song_to_popularity_node[song_id] = next_popularity_node

        curr_popularity_node.song_list.remove(song_id) if song_id in curr_popularity_node.song_list else None
        self.remove_node_if_no_song_exist(curr_popularity_node)


class UserPlayService:
    def __init__(self):
        self.user_plays = []
        self.user_plays_partitioned_by_user = defaultdict(list)

        self.user_song_play_index = {}
        self.song_to_unique_listeners = defaultdict(int)
        self.global_popularity = SongPopularityTracker()

    def add_user_play_event(self, user_id, song: Song):
        user_play_event = UserPlays(user_id=user_id, song=song, played_at=datetime.now())

        # Updating stream
        self.user_plays.append(user_play_event)
        self.user_plays_partitioned_by_user[user_id].append(user_play_event)

        if not self.user_song_play_index.get((user_id, song.song_id)):
            self.user_song_play_index[(user_id, song.song_id)] = True
            self.song_to_unique_listeners[song.song_id] += 1
            self.global_popularity.increase_unique_count_of_a_song(song_id=song.song_id)

    def get_song_analytics(self):
        # sort it with nlogn and return it
        analytics = [(song_id, unique_count) for song_id, unique_count in self.song_to_unique_listeners.items()]
        analytics.sort(key=lambda x: (x[1], x[0]))

        return analytics

    def get_optimised_song_analytics(self):
        # sort it with nlogn and return it
        head = self.global_popularity.head
        popularity_list = []

        while head:
            if head.song_list:
                popularity_list.append((head.play_count, head.song_list))
            head = head.next

        return popularity_list

    def get_user_streams(self):
        return self.user_plays_partitioned_by_user.get(user_id)


class MusicAnalytics:
    def __init__(self):
        self.song_index = {}
        self.user_play_service = UserPlayService()

    def add_song(self, song_id):
        self.song_index[song_id] = Song(song_id=song_id)
    
    def play_song(self, user_id, song_id):
        self.user_play_service.add_user_play_event(user_id=user_id, song=self.song_index[song_id])
    
    def print_analytics(self):
        sorted_songs = self.user_play_service.get_optimised_song_analytics()
        for play_count, song_ids in sorted_songs:
            print(f"Songs {song_ids} has been played {play_count} times")
    
    def print_recently_played(self, user_id, k):
        user_streams = self.user_play_service.get_user_streams()

        # You can use lru sort of data structure to get the recently played songs, 
        # you will be managing lru for each user 
        # in the linked list with a has map<this will only have a unique songs> and when a new song get played
        # you will be adding the song to the lru and if the lru is full you will be removing the oldest recently played song


music_analytics = MusicAnalytics()
music_analytics.add_song(1)
music_analytics.add_song(2)
music_analytics.add_song(3)
music_analytics.add_song(4)
music_analytics.play_song(1, 2)
music_analytics.play_song(1, 2)
music_analytics.play_song(1, 3)
music_analytics.play_song(1, 1)
music_analytics.play_song(2, 2)
music_analytics.play_song(2, 3)
music_analytics.play_song(1, 2)
music_analytics.play_song(3, 2)
music_analytics.play_song(3, 4)
music_analytics.print_analytics()
