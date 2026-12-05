"""Small stand-ins for androguard's APK and Analysis objects.

They let a check's test run without building an APK, so the tests work on
GitHub, where no APKs are stored. Each fake has only the parts the checks
use; add to it when a new check needs more.
"""

import re

from lxml import etree

ANDROID = "http://schemas.android.com/apk/res/android"


class FakeClass:
    def __init__(self, name):
        self.name = name


class FakeInstruction:
    def __init__(self, name, output):
        self.name = name
        self.output = output

    def get_name(self):
        return self.name

    def get_output(self):
        return self.output


class FakeMethod:
    def __init__(self, class_name, name, descriptor="()V"):
        self.class_name = class_name
        self.name = name
        self.descriptor = descriptor
        self.callers = []
        self.instructions = []

    def get_xref_from(self):
        return [(FakeClass(m.class_name), m, 0) for m in self.callers]

    def is_external(self):
        return False

    def get_method(self):
        return self  # androguard wraps the code in a second object; one is enough here

    def get_instructions(self):
        return self.instructions


class FakeAnalysis:
    """Holds methods and who calls them, like androguard's dx."""

    def __init__(self):
        self.methods = []

    def add_call(self, caller_class, caller_name, target_class, target_name, target_descriptor="()V", instructions=()):
        """Record that caller_class.caller_name calls target_class.target_name.

        target_descriptor tells overloads apart, for example
        "(Landroidx/biometric/BiometricPrompt$PromptInfo;)V". instructions are
        the caller's code, as (name, output) pairs, for checks that read the
        arguments passed. Returns the caller.
        """
        target = self._method(target_class, target_name, target_descriptor)
        caller = FakeMethod(caller_class, caller_name)
        caller.instructions = [FakeInstruction(name, output) for name, output in instructions]
        target.callers.append(caller)
        return caller

    def add_success_callback(self, callback_class, opens):
        """Record a success callback in callback_class that opens each screen in opens.

        opens holds type names such as "Lcom/example/SecretActivity;".
        """
        method = self._method(callback_class, "onAuthenticationSucceeded")
        for i, type_name in enumerate(opens):
            method.instructions.append(FakeInstruction("const-class", f"v{i}, {type_name}"))

    def find_methods(self, classname=".*", methodname=".*", descriptor=".*"):
        return [
            m for m in self.methods
            if re.match(classname, m.class_name) and re.match(methodname, m.name)
        ]

    def _method(self, class_name, name, descriptor="()V"):
        for m in self.methods:
            if m.class_name == class_name and m.name == name and m.descriptor == descriptor:
                return m
        method = FakeMethod(class_name, name, descriptor)
        self.methods.append(method)
        return method


class FakeApk:
    """An APK with a manifest.

    activities is a list of (name, exported) pairs, for example
    [(".MainActivity", True), (".SecretActivity", False)]. The first one is
    the launcher. Use None for exported to leave the attribute out.
    """

    def __init__(self, permissions=(), package="com.example", activities=()):
        self.permissions = list(permissions)
        self.package = package
        self.activities = list(activities)

    def get_permissions(self):
        return self.permissions

    def get_package(self):
        return self.package

    def get_main_activity(self):
        if not self.activities:
            return None
        name = self.activities[0][0]
        return self.package + name if name.startswith(".") else name

    def get_android_manifest_xml(self):
        manifest = etree.Element("manifest", nsmap={"android": ANDROID})
        application = etree.SubElement(manifest, "application")
        for i, (name, exported) in enumerate(self.activities):
            activity = etree.SubElement(application, "activity")
            activity.set(f"{{{ANDROID}}}name", name)
            if exported is not None:
                activity.set(f"{{{ANDROID}}}exported", "true" if exported else "false")
            if i == 0:
                intent_filter = etree.SubElement(activity, "intent-filter")
                etree.SubElement(intent_filter, "action").set(f"{{{ANDROID}}}name", "android.intent.action.MAIN")
        return manifest
