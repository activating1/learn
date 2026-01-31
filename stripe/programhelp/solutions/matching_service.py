"""
At Stripe, the sales team needs to find contact information for prospective customers. Each prospective customer is defined via its main domain name.
Stripe maintains a list of emails that can be contacted. For each contact, we collect job-related information including the department they work in and their seniority.


Your task is to find matching contacts for prospective customers. For a contact to match a customer, its email domain needs to match the customer domain.

Write a program that takes a list of domains and a list of contacts, and then prints emails of all matching contacts for each input domain.

Example input:



example input:

prospects = [
    {"domain": "startup.com"},
    {"domain": "enterprise.com"}
]

contacts = [
    {"email": "zara@startup.com", "department": "c-suite", "seniority": "ceo"},
    {"email": "mariana@startup.com", "department": "c-suite", "seniority": "founder"},
    {"email": "bob@enterprise.com", "department": "HR", "seniority": "vp"},
]
expected output:

startup.com: zara@startup.com, mariana@startup.com
enterprise.com: bob@enterprise.com

Additionally, for each prospect, we have an ordered list of preferred personas. Each persona is defined as a pair of department and seniority, concatenated with a dot. Contacts must meet a preferred persona, matching both the department and seniority, to be a good matching contact for the customer.



Update your program to include only contacts matching a preferred persona. When multiple contacts are available for a customer, they should be in the same order of the preferred personas as listed in the domains input. For each prospect, print the domain name along emails and personas of all matching contacts.

example input:



example input:

prospects = [
    {"domain": "startup.com", "personas": ["c-suite.founder", "c-suite.ceo"]},
    {"domain": "enterprise.com", "personas": ["finance.vp"]}
]

contacts = [
    {"email": "zara@startup.com", "department": "c-suite", "seniority": "ceo"},
    {"email": "mariana@startup.com", "department": "c-suite", "seniority": "founder"},
    {"email": "bob@enterprise.com", "department": "HR", "seniority": "vp"},
    {"email": "alice@startup.com", "department": "c-suite", "seniority": "cto"},
    {"email": "christoph@enterprise.com", "department": "finance", "seniority": "vp"}
]


expected output:

startup.com: mariana@startup.com (c-suite.founder), zara@startup.com (c-suite.ceo)
enterprise.com: christoph@enterprise.com (finance.vp)


# Enter your code here. Read input from STDIN. Print output to STDOUT
When stating preferred personas in the input, seniority or department can be a "wild card", indicating accepting any department/seniority. For example, *.vp  indicates accepting any contact with a VP seniority regardless of their department.



Update your program to handle "wild card" in preferred personas. Make sure to remove duplicates in the output.



example input:

prospects = [
 {"domain": "startup.com", "personas": ["c-suite.founder", "c-suite.*"]},
 {"domain": "enterprise.com", "personas": ["finance.vp", "*.vp"]}
]

contacts = [
    {"email": "zara@startup.com", "department": "c-suite", "seniority": "ceo"},
    {"email": "mariana@startup.com", "department": "c-suite", "seniority": "founder"},
    {"email": "bob@enterprise.com", "department": "HR", "seniority": "vp"},
    {"email": "alice@startup.com", "department": "c-suite", "seniority": "cto"},
    {"email": "christoph@enterprise.com", "department": "finance", "seniority": "vp"}
]
expected output:

startup.com: mariana@startup.com (c-suite.founder), zara@startup.com (c-suite.ceo), alice@startup.com (c-suite.cto)
enterprise.com: christoph@enterprise.com (finance.vp), bob@enterprise.com (HR.vp)
"""
from pydantic import BaseModel
from collections import defaultdict
import re


class Prospect(BaseModel):
    domain: str
    personas: list


class Contact(BaseModel):
    email: str
    department: str
    seniority: str

    @property
    def domain(self):
        username, domain = self.email.split("@")
        return domain

    @property
    def persona(self):
        return f"{self.department}.{self.seniority}"


class MatchingService:
    def __init__(self):
        self.prospects = []
        self.contacts = defaultdict(dict)

    def register_prospects(self, prospects):
        self.prospects = [Prospect(**prospect) for prospect in prospects]

    def register_contacts(self, contacts):
        contacts_obj = [Contact(**contact) for contact in contacts]

        for contact_obj in contacts_obj:
            if contact_obj.persona not in self.contacts[contact_obj.domain]:
                self.contacts[contact_obj.domain][contact_obj.persona] = []

            self.contacts[contact_obj.domain][contact_obj.persona].append(contact_obj)

    def get_all_contacts_corresponding_to_each_persona(self, match_str: str, domain):
        persona_keys = self.contacts[domain].keys()

        relevant_keys = []
        for persona_key in persona_keys:
            if re.match(f".{match_str}", persona_key):
                relevant_keys.append(persona_key)

        relevant_contacts = []
        for relevant_key in relevant_keys:
            relevant_contacts.extend(self.contacts[domain][relevant_key])

        return relevant_contacts

    def match_contacts(self):
        matching_contacts = {}
        for prospect in self.prospects:
            prospect_str = ""
            for contact in self.contacts[prospect.domain].values():
                prospect_str = prospect_str + ", " + contact.email

            matching_contacts[prospect.domain] = prospect_str.strip(", ")

        return matching_contacts

    def match_contacts_with_personas(self):
        matching_contacts = {}
        for prospect in self.prospects:
            prospect_str = ""

            relevant_contacts = self.contacts[prospect.domain]
            for persona in prospect.personas:
                relevant_contact = relevant_contacts[persona]
                prospect_str = prospect_str + ", " + f" {relevant_contact.email} ({relevant_contact.persona})"

            matching_contacts[prospect.domain] = prospect_str.strip(", ")

        return matching_contacts

    def match_contacts_with_star_personas(self):
        matching_contacts = {}
        for prospect in self.prospects:
            prospects = []

            for persona in prospect.personas:
                for relevant_contact in self.get_all_contacts_corresponding_to_each_persona(domain=prospect.domain, match_str=persona):
                    prospects.append(f"{relevant_contact.email} ({relevant_contact.persona}")

            matching_contacts[prospect.domain] = prospects

        return matching_contacts

# prospects = [
#     {"domain": "startup.com"},
#     {"domain": "enterprise.com"},
#     {"domain": "test.com"}
# ]
#
# contacts = [
#     {"email": "zara@startup.com", "department": "c-suite", "seniority": "ceo"},
#     {"email": "mariana@startup.com", "department": "c-suite", "seniority": "founder"},
#     {"email": "bob@enterprise.com", "department": "HR", "seniority": "vp"},
#     {"email": "xuyh@wr", "department": "HR", "seniority": "vp"}
# ]
#
# matching_service = MatchingService()
# matching_service.register_contacts(contacts)
# matching_service.register_prospects(prospects)
# print(matching_service.match_contacts())

#
# prospects = [
#     {"domain": "startup.com", "personas": ["c-suite.founder", "c-suite.ceo"]},
#     {"domain": "enterprise.com", "personas": ["finance.vp"]}
# ]
#
# contacts = [
#     {"email": "zara@startup.com", "department": "c-suite", "seniority": "ceo"},
#     {"email": "mariana@startup.com", "department": "c-suite", "seniority": "founder"},
#     {"email": "bob@enterprise.com", "department": "HR", "seniority": "vp"},
#     {"email": "alice@startup.com", "department": "c-suite", "seniority": "cto"},
#     {"email": "christoph@enterprise.com", "department": "finance", "seniority": "vp"}
# ]
# matching_service = MatchingService()
# matching_service.register_contacts(contacts)
# matching_service.register_prospects(prospects)
# print(matching_service.match_contacts_with_personas())
#

prospects = [
 {"domain": "startup.com", "personas": ["c-suite.founder", "c-suite.*"]},
 {"domain": "enterprise.com", "personas": ["finance.vp", "*.vp"]}
]

contacts = [
    {"email": "zara@startup.com", "department": "c-suite", "seniority": "ceo"},
    {"email": "mariana@startup.com", "department": "c-suite", "seniority": "founder"},
    {"email": "bob@enterprise.com", "department": "HR", "seniority": "vp"},
    {"email": "alice@startup.com", "department": "c-suite", "seniority": "cto"},
    {"email": "christoph@enterprise.com", "department": "finance", "seniority": "vp"}
]
matching_service = MatchingService()
matching_service.register_contacts(contacts)
matching_service.register_prospects(prospects)
print(matching_service.match_contacts_with_star_personas())

