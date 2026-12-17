import QtQuick
import QtTest
import "../../plugin/contents/ui/js/window-rules.mjs" as Rules
TestCase {
    name: "WindowRules"
    function test_actions() {
        const forced = Rules.parseList(" steam_app_42, My Game, firefox.desktop, ")
        const ignored = Rules.parseList("firefox, Video Player")
        compare(Rules.action("STEAM_APP_42.desktop","",forced,ignored),"pause")
        compare(Rules.action("","my game",forced,ignored),"pause")
        compare(Rules.action("firefox","",forced,ignored),"ignore")
        compare(Rules.action("steam_app_42","Video Player",forced,ignored),"ignore")
        compare(Rules.action("steam_app_420","",forced,ignored),"default")
        compare(Rules.action(null,undefined,forced,ignored),"default")
    }
}
