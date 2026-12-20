import 'package:cb_dews_nepal/core/server_address.dart';
import 'package:flutter_test/flutter_test.dart';

const standardRelease = ServerAddressPolicy(allowLanHttp: false, allowLocalhostHttp: false);
const standardDebug = ServerAddressPolicy(allowLanHttp: false, allowLocalhostHttp: true);
const lanDemo = ServerAddressPolicy(allowLanHttp: true, allowLocalhostHttp: true);

String? ok(String input, ServerAddressPolicy policy) => checkServerAddress(input, policy).url;
AddressProblem? refused(String input, ServerAddressPolicy policy) => checkServerAddress(input, policy).problem;

void main() {
  group('which build accepts what', () {
    test('policies follow the build', () {
      final release = ServerAddressPolicy.forBuild(isLanDemo: false, isRelease: true);
      expect([release.allowLanHttp, release.allowLocalhostHttp], [false, false]);
      final debug = ServerAddressPolicy.forBuild(isLanDemo: false, isRelease: false);
      expect([debug.allowLanHttp, debug.allowLocalhostHttp], [false, true]);
      final demo = ServerAddressPolicy.forBuild(isLanDemo: true, isRelease: true);
      expect([demo.allowLanHttp, demo.allowLocalhostHttp], [true, true]);
    });

    test('https is accepted by every build', () {
      for (final policy in [standardRelease, standardDebug, lanDemo]) {
        expect(ok('https://cbdews.example.org', policy), 'https://cbdews.example.org');
      }
    });

    test('standard release build: never plain http, not even to a LAN address', () {
      expect(refused('http://192.168.1.95', standardRelease), AddressProblem.httpsRequired);
      expect(refused('http://localhost:8000', standardRelease), AddressProblem.httpsRequired);
    });

    test('standard debug build: plain http only to this phone (adb reverse)', () {
      expect(ok('http://localhost:8000', standardDebug), 'http://localhost:8000');
      expect(ok('http://127.0.0.1:8000', standardDebug), 'http://127.0.0.1:8000');
      expect(refused('http://192.168.1.95', standardDebug), AddressProblem.httpsRequired);
    });

    test('LAN demo build: plain http to private local network addresses', () {
      expect(ok('http://192.168.1.95', lanDemo), 'http://192.168.1.95');
      expect(ok('http://192.168.137.1', lanDemo), 'http://192.168.137.1'); // Windows Mobile Hotspot
      expect(ok('http://10.0.0.5:8080', lanDemo), 'http://10.0.0.5:8080');
      expect(ok('http://172.16.0.1', lanDemo), 'http://172.16.0.1');
      expect(ok('http://172.31.255.254', lanDemo), 'http://172.31.255.254');
      expect(ok('http://localhost:8000', lanDemo), 'http://localhost:8000');
    });

    test('LAN demo build: still no plain http to the internet', () {
      expect(refused('http://8.8.8.8', lanDemo), AddressProblem.httpOnlyOnLocalNetwork);
      expect(refused('http://172.32.0.1', lanDemo), AddressProblem.httpOnlyOnLocalNetwork); // just outside 172.16/12
      expect(refused('http://cbdews.example.org', lanDemo), AddressProblem.httpOnlyOnLocalNetwork);
      expect(refused('http://192.168.1.95.example.org', lanDemo), AddressProblem.httpOnlyOnLocalNetwork);
    });
  });

  group('cleaning up what was typed or scanned', () {
    test('without a scheme: http in the LAN demo build, https otherwise', () {
      expect(ok('192.168.1.95', lanDemo), 'http://192.168.1.95');
      expect(ok('cbdews.example.org', standardRelease), 'https://cbdews.example.org');
      expect(refused('192.168.1.95', standardRelease), isNull); // becomes https://192.168.1.95: allowed
    });

    test('spaces, a trailing slash and capitals are removed', () {
      expect(ok('  http://192.168.1.95/  ', lanDemo), 'http://192.168.1.95');
      expect(ok('HTTPS://CBDEWS.Example.ORG/', standardRelease), 'https://cbdews.example.org');
    });

    test('the port is kept', () {
      expect(ok('http://192.168.1.95:8000', lanDemo), 'http://192.168.1.95:8000');
    });

    test('only the address: no path, query or login part', () {
      expect(refused('http://192.168.1.95/api/', lanDemo), AddressProblem.hasPath);
      expect(refused('http://192.168.1.95/?x=1', lanDemo), AddressProblem.hasPath);
      expect(refused('http://user:pw@192.168.1.95', lanDemo), AddressProblem.hasPath);
    });

    test('nonsense is refused', () {
      expect(refused('', lanDemo), AddressProblem.empty);
      expect(refused('   ', lanDemo), AddressProblem.empty);
      expect(refused('http://', lanDemo), AddressProblem.invalid);
      expect(refused('http://192.168.1.300', lanDemo), AddressProblem.invalid);
      expect(refused('http://192.168.1', lanDemo), AddressProblem.invalid);
      expect(refused('hello world', lanDemo), AddressProblem.invalid);
      expect(refused('ftp://192.168.1.95', lanDemo), AddressProblem.unsupportedScheme);
    });
  });
}
