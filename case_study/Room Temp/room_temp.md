Premise
You want to build a system that automatically sets the temperature of various rooms within a building based on who is present. Suppose each person who works in the building has an app that allows them to vote whether a room is too hot or too cold.

How would you design such a system?

Objective:
* maximize user comfort

You can assume the following pieces to already exist:
An existing HVAC (Heating, Ventilation & Air Conditioning) system which exposes an API in the local network with two endpoints:
* Set target temperature for a given room to X degrees
* Get the current temperature in a given room
 
Assume the mobile app has a way to determine which room the phone is currently in.

Please cover (in any order):
* How you’re calculating the target temperatures for each room (rough algorithm)
* The API(s) that the mobile app will be calling
* Data model for any state required for your approach
* A system diagram of the different infrastructure components


Non function:
1. Temp Change should not happen very frequently.
2. Scalability.
3. Availability & Eventual Consistent
4. Latency on vote api should be <100ms
5. It should also handle peak loads at times.



Entities:

User
Vote:
Event:

API: 
1. POST: /api/vote
Body: {
         Vote: Enum
}







System Design:










Avg Algo:


Current AC temp: 25C
Person1: Hot
Person2: Cold


Curr = 25

R1: 

Hot: -1
Cold: 1

10 People: Hot
20: People: Cold



(10*-+20*1)/100 = -0.01


# We 
￼
