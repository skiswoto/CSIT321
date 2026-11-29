"""Helpers shared by the static checks.

Checks receive androguard's APK and Analysis objects (see README.md). This
module holds the facts and lookups more than one check needs, so each check
file stays short. Only Shawn edits it.

Taken from analysis/spikes/find_prompt.py, which tested them on Bio-V,
Aegis 3.4.3 and KeePassDX 4.5.8 (PRD 7.2, 12.7).
"""

# The authenticate() methods we look for, by class (androguard's type names).
PROMPT_CLASSES = {
    "Landroidx/biometric/BiometricPrompt;": "androidx BiometricPrompt",
    "Landroid/hardware/biometrics/BiometricPrompt;": "framework BiometricPrompt",
    "Landroid/hardware/fingerprint/FingerprintManager;": "FingerprintManager (deprecated)",
    "Landroidx/core/hardware/fingerprint/FingerprintManagerCompat;": "FingerprintManagerCompat (deprecated)",
}

# Manifest permissions that declare biometric use.
BIOMETRIC_PERMISSIONS = (
    "android.permission.USE_BIOMETRIC",
    "android.permission.USE_FINGERPRINT",
)

# Calls made from inside these packages are the libraries' own internals
# (androidx BiometricPrompt calls the framework one), not the app's code.
LIBRARY_PREFIXES = ("Landroidx/", "Landroid/", "Lcom/google/android/", "Lkotlin/", "Lkotlinx/")


ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


def to_dotted(type_name):
    """Lcom/example/Main; -> com.example.Main"""
    return type_name[1:-1].replace("/", ".")


def to_type_name(dotted):
    """com.example.Main -> Lcom/example/Main;"""
    return "L" + dotted.replace(".", "/") + ";"


def location(method):
    """The "class.method" form every check uses for its location field."""
    return f"{to_dotted(method.class_name)}.{method.name}"


def exact(type_name):
    """find_methods takes regular expressions, so escape $ and anchor the name."""
    return "^" + type_name.replace("$", r"\$") + "$"


def app_calls_to(dx, class_name, method_name):
    """Methods in the app's own code that call class_name.method_name.

    Returns (target, caller) pairs: target is the method called, caller the
    app method that calls it. Calls from library packages are left out.
    """
    calls = []
    for target in dx.find_methods(classname=exact(class_name), methodname="^" + method_name + "$"):
        for caller_class, caller, _offset in target.get_xref_from():
            if not caller_class.name.startswith(LIBRARY_PREFIXES):
                calls.append((target, caller))
    return calls


def read_activities(apk):
    """Each Activity in the manifest, keyed by type name (Lcom/x/Main;).

    Each value says whether the Activity is the launcher and whether other
    apps can open it ("exported").
    """
    manifest = apk.get_android_manifest_xml()
    package = apk.get_package()
    launcher = apk.get_main_activity()
    activities = {}

    for node in manifest.iter("activity", "activity-alias"):
        name = node.get(ANDROID_NS + "name")
        if name.startswith("."):
            name = package + name
        # Before Android 12, an Activity with an intent filter and no
        # android:exported attribute is exported by default.
        exported_attr = node.get(ANDROID_NS + "exported")
        if exported_attr is not None:
            exported = exported_attr == "true"
        else:
            exported = bool(node.findall("intent-filter"))

        activities[to_type_name(name)] = {
            "activity": name,
            "launcher": name == launcher,
            "exported": exported,
        }
    return activities


def opened_after_success(dx):
    """Classes the app's success callbacks refer to, by type name.

    Looks inside every onAuthenticationSucceeded method in the app's own code
    for class references (const-class), which is how Kotlin and Java name the
    screen in Intent(this, SecretActivity::class.java). Returns a dict of
    {type name: the callback's "class.method"}. A screen opened through a
    helper method, or by name in a string, is not found.
    """
    opened = {}
    for method in dx.find_methods(methodname="^onAuthenticationSucceeded$"):
        if method.is_external() or method.class_name.startswith(LIBRARY_PREFIXES):
            continue
        for instruction in method.get_method().get_instructions():
            if instruction.get_name() == "const-class":
                type_name = instruction.get_output().split(", ")[-1]
                opened.setdefault(type_name, location(method))
    return opened
