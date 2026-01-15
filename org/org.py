import threading


class Employee:
    def __init__(self, id):
        self.id = id


class Group:
    def __init__(self, employees, groups):
        self.employees = employees
        self.groups = groups

    def __str__(self):
        return f"Group with employee ids: {[employee.id for employee in self.employees]}"


group5 = Group(
    employees=[Employee(id=10), Employee(id=11)],
    groups=[]
)
group4 = Group(
    employees=[Employee(id=8), Employee(id=9)],
    groups=[group5]
)
group3 = Group(
    employees=[Employee(id=6), Employee(id=7)],
    groups=[]
)
group2 = Group(
    employees=[Employee(id=4), Employee(id=5)],
    groups=[]
)
group1 = Group(
    employees=[Employee(id=1), Employee(id=2), Employee(id=3)],
    groups=[group2, group4, group3]
)

class Org:
    _instance = None
    instance_lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls.instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, group=None):
        if hasattr(self, "_initialized"):
            return

        self.group = group
        self._initialized = True
        self.write_lock = threading.Lock()
        self.read_lock = threading.Lock()
        self.read_count=0

    def add_group(self, group, parent_group=None):
        with self.write_lock:
            if parent_group:
                parent_group.groups.append(group)
            else:
                self.group = group

    def add_employee(self, employee, group):
        with self.write_lock:
            group.employees.append(employee)
    
    def remove_group(self, group, parent_group):
        with self.write_lock:
            parent_group.groups.remove(group)
    
    def remove_employee(self, employee, group):
        with self.write_lock:
            group.employees = [e for e in group.employees if e.id != employee.id]

    def get_common_parent(self, group, employee_ids):
        matched_employees = set()
        for employee in group.employees:
            if employee.id in employee_ids:
                matched_employees.add(employee.id)

        for _group in group.groups:
            _employee_ids_or_group = self.get_common_parent(_group, employee_ids)
            if type(_employee_ids_or_group) == Group:
                return _employee_ids_or_group
            matched_employees.update(_employee_ids_or_group)

        if matched_employees == employee_ids:
            return group

        return matched_employees

    def acquire_read_lock_while_incrementing_counter(self):
        self.read_lock.acquire()
        self.read_count+=1
        if self.read_count == 1:
            self.write_lock.acquire()
        self.read_lock.release()

    def acquire_read_lock_while_decrementing_counter(self):
        self.read_lock.acquire()
        self.read_count-=1
        if self.read_count ==0:
            self.write_lock.release()
        self.read_lock.release()

    def get_common_parent_for_employees(self, employee_ids):
        # this will wait for any write happening if not then it proceed.
        self.acquire_read_lock_while_incrementing_counter()
        try:
            x = self.get_common_parent(self.group, employee_ids)
            return x
        finally:
            self.acquire_read_lock_while_decrementing_counter()



org = Org()
org.add_group(group1)
print(org.get_common_parent_for_employees({10,11}))
print(org.get_common_parent_for_employees({10,8}))
print(org.get_common_parent_for_employees({10,4}))


def get_common_parent(root):
    total_child_covered = set()
    for child in root.childs:
        childs_covered = get_common_parent(child)
        if type(childs_covered) == type(root):
            return childs_covered
        total_child_covered += childs_covered

    if total_child_covered == children_to_found:
        return total_child_covered
