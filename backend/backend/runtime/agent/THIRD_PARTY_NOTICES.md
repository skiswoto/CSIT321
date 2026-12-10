# Bundled probe dependencies

`../probe.bundle.js` includes the unmodified `frida-java-bridge` 7.0.9 implementation and its runtime dependencies, bundled with frida-compile 19.0.5. The bridge is an open-source Frida component, not Touchstone-authored code or branding.

Source and license: https://github.com/frida/frida-java-bridge/tree/7.0.9
SPDX: LGPL-2.0 WITH WxWindows-exception-3.1.

The source, precise dependency versions and reproducible build command are provided by `probe.js`, `package.json` and `package-lock.json`. To rebuild, run `npm ci` and `npm run build` in this directory. The prebuilt bundle means users need not install the compiler to run assessments.

The compiler is build-time tooling. Its license is available at https://github.com/frida/frida-compile/blob/main/LICENSE.md.

The wxWindows exception text is included in `FRIDA_COPYING`, with the GNU Library GPL text in `LGPL-2.0.txt`. MIT-licensed runtime shims are accompanied by `BASE64-JS_LICENSE`, `BUFFER_LICENSE` and `IEEE754_LICENSE`.
