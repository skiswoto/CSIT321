"""Small stand-ins for androguard's APK and Analysis objects.

They let a check's test run without building an APK, so the tests work on
GitHub, where no APKs are stored. Each fake has only the parts the checks
use; add to it when a new check needs more.
"""

import re


class FakeClass:
    def __init__(self, name):
        self.name = name


class FakeMethod:
    def __init__(self, class_name, name, descriptor="()V"):
        self.class_name = class_name
        self.name = name
        self.descriptor = descriptor
        self.callers = []

    def get_xref_from(self):
        return [(FakeClass(m.class_name), m, 0) for m in self.callers]


class FakeAnalysis:
    """Holds methods and who calls them, like androguard's dx."""

    def __init__(self):
        self.methods = []

    def add_call(self, caller_class, caller_name, target_class, target_name):
        """Record that caller_class.caller_name calls target_class.target_name."""
        target = self._method(target_class, target_name)
        target.callers.append(FakeMethod(caller_class, caller_name))

    def find_methods(self, classname=".*", methodname=".*", descriptor=".*"):
        return [
            m for m in self.methods
            if re.match(classname, m.class_name) and re.match(methodname, m.name)
        ]

    def _method(self, class_name, name):
        for m in self.methods:
            if m.class_name == class_name and m.name == name:
                return m
        method = FakeMethod(class_name, name)
        self.methods.append(method)
        return method


class FakeApk:
    def __init__(self, permissions=()):
        self.permissions = list(permissions)

    def get_permissions(self):
        return self.permissions
