import itertools
import os
import re

from locust import HttpUser, task
from locust.exception import StopUser

QUIZ_ID = int(os.environ.get("QUIZ_ID", "1"))   
PASSWORD = "Password123"
account_numbers = itertools.count(1)        

def pick_answer(question_html, qtype):
    values = [int(v) for v in re.findall(r'value="(\d+)"', question_html)]
    if not values:
        return None
    if qtype in ("mcq", "true_false"):
        return values[0]                       
    if qtype == "multi_select":
        return [values[0]]                     
    if qtype == "matching":
        lefts = re.findall(r'data-left-id="(\d+)"', question_html)
        return {left: values[0] for left in lefts}  
    return None


class StudentUser(HttpUser):

    def on_start(self):
        n = next(account_numbers)
        self.client.post("/auth/login", name="login",
                         data={"email": f"loadtest{n:02d}@zewailcity.edu.eg",
                               "password": PASSWORD})

    @task
    def take_quiz(self):
        self.client.get("/dashboard/", name="dashboard")

        response = self.client.post(f"/attempts/start/{QUIZ_ID}", name="start quiz")
        match = re.search(r"/attempts/(\d+)", response.url)
        if not match:
            raise StopUser()                    
        attempt_id = match.group(1)

        for block in response.text.split('class="question"')[1:]:
            qid = int(re.search(r'data-question-id="(\d+)"', block).group(1))
            qtype = re.search(r'data-type="(\w+)"', block).group(1)
            self.client.post(f"/attempts/{attempt_id}/autosave", name="autosave",
                             json={"question_id": qid, "selected": pick_answer(block, qtype)})

        self.client.post(f"/attempts/{attempt_id}/submit", name="submit")
        raise StopUser()                       