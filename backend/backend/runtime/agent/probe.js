/* Observe only: callbacks, keys and authentication results are never changed.
 * The Java bridge is bundled for Frida 17, which does not embed it in GumJS.
 */
import Java from 'frida-java-bridge';

let options, clock, authStart = null, attempt = 0, complete = false;
let callbackDepth = 0, pending = null, customEnd = null;
let recovering = false, measurementClosed = false;
const hooked = new Set();
function now() { return clock.elapsedRealtimeNanos().toString(); }
function emit(kind, fields = {}) { send({kind, ...fields}); }

function hookCallback(value) {
  if (!value || !value.$className || /^(android\.|androidx\.|java\.|kotlin\.|com\.android\.)/.test(value.$className)) return;
  // applicationId may have a .debug or flavor suffix that the Java namespace
  // does not share. Callback registrations, not package prefixes, identify it.
  if (!value.onAuthenticationSucceeded || !value.onAuthenticationFailed) return;
  const name = value.$className;
  const cls = Java.use(name);
  for (const [method, outcome] of [
    ['onAuthenticationSucceeded', 'success'],
    ['onAuthenticationFailed', 'failure'],
    ['onAuthenticationError', 'error'],
  ]) {
    const key = name + '.' + method;
    if (hooked.has(key) || !cls[method]) continue;
    hooked.add(key);
    for (const original of cls[method].overloads) {
      original.implementation = function (...args) {
        if (authStart === null || callbackDepth > 0 || (complete && !recovering)) return original.apply(this, args);
        if (recovering) {
          callbackDepth++;
          let thrown = false;
          try { return original.apply(this, args); }
          catch (e) { thrown = true; throw e; }
          finally {
            callbackDepth--;
            emit('recovery_callback', {outcome, handler_threw: thrown,
                 error_code: outcome === 'error' ? Number(args[0]) : null});
          }
        }
        const start = now();
        callbackDepth++;
        pending = {outcome, auth_ns: authStart, callback_ns: start, attempt,
                   callback_class: name, callback_method: method,
                   error_code: outcome === 'error' ? Number(args[0]) : null};
        let thrown = false;
        try { return original.apply(this, args); }
        catch (e) { thrown = true; throw e; }
        finally {
          const end = now();
          callbackDepth--;
          complete = true;
          emit('measurement', {...pending, callback_return_ns: end,
               decision_ns: options.decision_class ? customEnd : null,
               handler_threw: thrown});
          // An asynchronous decision method may still supply its timestamp.
        }
      };
    }
  }
}

function instrument() {
  clock = Java.use('android.os.SystemClock');
  if (options.decision_class) {
    try {
      const cls = Java.use(options.decision_class);
      if (!cls[options.decision_method]) throw new Error('method not found');
      for (const original of cls[options.decision_method].overloads) {
        original.implementation = function (...args) {
          const result = original.apply(this, args);
          if (pending && !measurementClosed && customEnd === null) {
            customEnd = now();
            emit('decision', {attempt, decision_ns: customEnd});
          }
          return result;
        };
      }
    } catch (e) { emit('endpoint_error', {detail: String(e)}); }
  }
  const names = ['androidx.biometric.BiometricPrompt', 'android.hardware.biometrics.BiometricPrompt',
                 'android.hardware.fingerprint.FingerprintManager'];
  let count = 0;
  for (const name of names) {
    try {
      const cls = Java.use(name);
      if (name.startsWith('androidx.')) {
        for (const original of cls.$init.overloads) {
          original.implementation = function (...args) {
            args.forEach(hookCallback);
            return original.apply(this, args);
          };
        }
      }
      for (const original of cls.authenticate.overloads) {
        original.implementation = function (...args) {
          args.forEach(hookCallback);
          // Prefer the app's AndroidX authenticate call to its nested framework call.
          if (authStart === null) {
            authStart = now(); attempt++;
            emit('authenticate', {auth_ns: authStart, attempt, api: name});
          }
          return original.apply(this, args);
        };
        count++;
      }
    } catch (_) { /* Not every app/API includes every class. */ }
  }
  let smallest = null;
  for (let i = 0; i < 100; i++) {
    const a = Number(now()), b = Number(now()), delta = b - a;
    if (delta > 0 && (smallest === null || delta < smallest)) smallest = delta;
  }
  emit('ready', {hooks: count, clock_read_floor_ns: smallest});
}

rpc.exports = {
  configure(value) {
    options = value;
    Java.perform(instrument);
    return true;
  },
  beginrecovery() {
    // A successful recovery must never fill a missing failed-trial M2 value.
    measurementClosed = true;
    recovering = true;
    return true;
  },
};
