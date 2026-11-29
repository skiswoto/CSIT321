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


def to_dotted(type_name):
    """Lcom/example/Main; -> com.example.Main"""
    return type_name[1:-1].replace("/", ".")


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
