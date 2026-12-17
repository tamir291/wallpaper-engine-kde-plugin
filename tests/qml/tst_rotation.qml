import QtQuick
import QtTest
import "../../plugin/contents/ui/js/rotation.mjs" as Rotation

TestCase {
    name: "MonitorRotation"
    property var catalog: ["a", "b", "c"].map(id => ({workshopid:id, type:"scene", file:"scene.json"}))
    function test_sequence() {
        const queue = JSON.stringify({ids:["c","missing","b","b"],order:"sequence"})
        compare(Rotation.nextItem(catalog, queue, "c").workshopid, "b")
        compare(Rotation.nextItem(catalog, queue, "b").workshopid, "c")
        compare(Rotation.nextItem(catalog, queue, "a").workshopid, "c")
    }
    function test_shuffle() {
        compare(Rotation.nextItem(catalog, "{}", "a", () => 0).workshopid, "b")
        compare(Rotation.nextItem(catalog, '{"ids":["c","b"]}', "b").workshopid, "c")
    }
    function test_missing() {
        for (const input of ["{", "null", "[]", '{"ids":false}', '{"ids":["gone"]}'])
            compare(Rotation.nextItem(catalog, input, "a"), null)
        compare(Rotation.nextItem([], "{}", "a"), null)
    }
}
