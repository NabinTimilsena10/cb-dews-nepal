import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
    id("com.google.gms.google-services") // uses google-services.json (not in Git)
}

// The "lanDemo" release APK is signed with a DEMO key that is kept outside the repository,
// in your user folder (never committed): ~/.cbdews/demo-signing.properties holds
// storeFile (full path to the .jks), storePassword, keyAlias and keyPassword.
// See docs/demo-runbook.md. It is only for installing the demo on phones by hand,
// never for Google Play.
val demoSigningFile = file("${System.getProperty("user.home")}/.cbdews/demo-signing.properties")
val demoSigning = Properties().apply {
    if (demoSigningFile.exists()) demoSigningFile.inputStream().use { load(it) }
}

android {
    namespace = "np.cbdews.cb_dews_nepal"
    // flutter_local_notifications needs at least 37 (Flutter's default is 36).
    compileSdk = 37
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
        // Needed by flutter_local_notifications to support older Android versions.
        isCoreLibraryDesugaringEnabled = true
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "np.cbdews.cb_dews_nepal"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (demoSigningFile.exists()) {
            create("demo") {
                storeFile = file(demoSigning.getProperty("storeFile"))
                storePassword = demoSigning.getProperty("storePassword")
                keyAlias = demoSigning.getProperty("keyAlias")
                keyPassword = demoSigning.getProperty("keyPassword")
            }
        }
    }

    // Two builds of the same app (same application id, so push keeps working with the one
    // google-services.json; installing one replaces the other on a phone):
    //   standard - the normal app. Release builds talk to the server over HTTPS only.
    //   lanDemo  - ONLY for the laptop-over-Wi-Fi demo: may use plain http:// to a local
    //              network address (src/lanDemo/res/xml/network_security_config.xml), shows
    //              "LAN demo build" in Settings and "CB-DEWS LAN demo" under its icon.
    // Build it with: flutter build apk --release --flavor lanDemo
    flavorDimensions += "build"
    productFlavors {
        create("standard") {
            dimension = "build"
            manifestPlaceholders["appLabel"] = "CB-DEWS Nepal"
            // TODO: a real release key for the standard build. Debug keys for now, so
            // `flutter run --release` works (as before).
            signingConfig = signingConfigs.getByName("debug")
        }
        create("lanDemo") {
            dimension = "build"
            manifestPlaceholders["appLabel"] = "CB-DEWS LAN demo"
            versionNameSuffix = "-lan-demo"
            signingConfig = signingConfigs.findByName("demo")
        }
    }
}

// A clear message instead of an unsigned APK when the demo key is missing.
tasks.configureEach {
    if (name == "preLanDemoReleaseBuild") {
        doFirst {
            if (!demoSigningFile.exists()) {
                throw GradleException(
                    "The LAN demo key is missing: create ${demoSigningFile.path} (see docs/demo-runbook.md).",
                )
            }
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

dependencies {
    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.4")
}
