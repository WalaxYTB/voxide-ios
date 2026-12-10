import UIKit
import Capacitor

// iOS 27 arrête au lancement toute app qui n'utilise pas les « scènes » d'UIKit
// (refus App Store 3.77.1 : _UIApplicationEvaluateRuntimeIssueForNoSceneLifecycleAdoption).
// La fenêtre et le Main.storyboard (CAPBridgeViewController) sont créés par UIKit
// grâce à UISceneStoryboardFile dans Info.plist ; ce délégué relaie seulement les liens.
class SceneDelegate: UIResponder, UIWindowSceneDelegate {

    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard scene is UIWindowScene else { return }
        // certains plugins cherchent encore la fenêtre sur le délégué de l'app
        (UIApplication.shared.delegate as? AppDelegate)?.window = window
        for ctx in connectionOptions.urlContexts {
            _ = ApplicationDelegateProxy.shared.application(UIApplication.shared, open: ctx.url, options: [:])
        }
        if let activity = connectionOptions.userActivities.first {
            _ = ApplicationDelegateProxy.shared.application(UIApplication.shared, continue: activity, restorationHandler: { _ in })
        }
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        for ctx in URLContexts {
            _ = ApplicationDelegateProxy.shared.application(UIApplication.shared, open: ctx.url, options: [:])
        }
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        _ = ApplicationDelegateProxy.shared.application(UIApplication.shared, continue: userActivity, restorationHandler: { _ in })
    }
}
