"""
Middleware Router
a) We want to implement a middleware router for our web service, which based on the path returns different strings
Our interface for the router looks something like:
Interface Router {
Fun addRoute(path: String, result: String) : Unit;
Fun callRoute(path:String) :String;
}

Usage:
Router.addRoute(“/bar” , “result)
Router.callRoute(“/bar”) -> “result”

Scale Up 1 – Wildcards using ordered checking
Scale Up 2 – PathParams

"""
from cosell.org.router.router2 import *

router = Router()
router.add_router("/users/:id", "Hello")
router.add_router("/users/:userId/posts/:postId/*", "Hello2")
router.add_router("/users/*", "Hello3")
router.add_router("/users/123", "Hello4")
router.add_router("/users/1233", "Hello5")
router.add_router("/users/123/*/xyz", "Hello6")

print(router.head)
print(router.get_router_result("/users/124"))
print(router.get_router_result("/users/12/posts/13/nikh"))
print(router.get_router_result("/users/124/123"))
print(router.get_router_result("/users/1"))