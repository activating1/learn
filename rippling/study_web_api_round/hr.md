Machine coding

Ability to work with http
Building clean api
Writing paintable codewityh oops
Though testing
Understanding of locking
Data modeling
Performant code beyond also testing
Ability to work collaboratively
Requirement gathering ability and product mindset
Driven conversation
Ex - initial 3 min - reqsirment discussion
We want to build a question and answer workflow-> assuming stack overflow 
Mvp 
Initial repo will be provided
Code 

-> coding 40 mins
In memory data 
Create 2 end points -> create a question, list all questions
You can Look up syntax 

Prompt -> we want to support ranking question by upvote
Concurrency save for vote api


Next 45 mins -> verbal discussion -> we will want to support ranking question by upvote

Double vote, how can we avoid that problem
How would you store the votes, this will allow the double vote

Anything except that -> 

In a in memory implementation, has map, what will happen if multiple user votes for the same across different concurrent request-> locks are not requirement in python if Gil is mentioned


We use a db in reality , some db dont require locking in our case, how would you know which particular db will handle that for us.
Acid properties deep dive

Api designs
- After we release this to much larger scale 1 client who uses scroll though all million of questions.
- Pagination deep dive
- What are diff type of pagination
What http status code you would return as part of validation on bad user or client input

Performance 
- Assume that -> 
- We get reports some pages are loading slowly, how would you find the cause?
- What metrics would you to add to find the slowness
- App usage metrics
- Peak concurrency users, total concurrent request, user usage metrics, hardcore metrics, cpu.
- What are some potential cause of slowness
- Database can not handle numerous request
- Servers are far.
- Web server can not handle the request
- Frontend issues related to our service
- Lack of bandwidth
- Too many connections
- Retires for dependencies
- Inefficient code

Whata re something you could do to resolve the problem,
- Scale our servers
- Near servers
- Rate limit per server
- Adding cache
- Add db indexes
- Sharing
- Distributed server for search
- 

Security part
- If we are a building this service for username and auth -> hashing
- What good also to choose
- Sha 256+ salt
- What makes it good-> low collision, 
What are some attack type that you would make this app resilient to
Dedash, sql injection, 

How do you prevent sql injection attack, validate input, skip or sanitise input, prepare input, 





