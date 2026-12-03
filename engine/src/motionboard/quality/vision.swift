// mb-vision: count people, faces and animals in images and measure how far each image drifts from the first.
// Usage: mb-vision <image> [<image> ...]   Prints one JSON array, one object per image, in argument order.
// Built on demand by motionboard.quality.vision with swiftc; uses only Apple's Vision framework (no downloads).
import AppKit
import Foundation
import Vision

func cgImage(_ path: String) -> CGImage? {
    guard let img = NSImage(contentsOfFile: path) else { return nil }
    var rect = CGRect(origin: .zero, size: img.size)
    return img.cgImage(forProposedRect: &rect, context: nil, hints: nil)
}

var prints: [VNFeaturePrintObservation?] = []
var out: [[String: Any]] = []
for path in CommandLine.arguments.dropFirst() {
    guard let cg = cgImage(path) else {
        out.append(["path": path, "error": "unreadable image"])
        prints.append(nil)
        continue
    }
    let humans = VNDetectHumanRectanglesRequest()
    humans.upperBodyOnly = false
    let faces = VNDetectFaceRectanglesRequest()
    let animals = VNRecognizeAnimalsRequest()
    let fp = VNGenerateImageFeaturePrintRequest()
    let handler = VNImageRequestHandler(cgImage: cg, options: [:])
    do {
        try handler.perform([humans, faces, animals, fp])
    } catch {
        out.append(["path": path, "error": "\(error)"])
        prints.append(nil)
        continue
    }
    let h = (humans.results ?? []).filter { $0.confidence > 0.5 }
    let f = (faces.results ?? []).filter { $0.confidence > 0.5 }
    let a = (animals.results ?? []).filter { $0.confidence > 0.5 }
    out.append([
        "path": path,
        "humans": h.count,
        "faces": f.count,
        "animals": a.compactMap { $0.labels.first?.identifier },
        "human_boxes": h.map { [$0.boundingBox.minX, $0.boundingBox.minY, $0.boundingBox.width, $0.boundingBox.height] },
    ])
    prints.append(fp.results?.first)
}
if let first = prints.first, let base = first {
    for i in 0..<out.count {
        if let p = prints[i] {
            var d: Float = 0
            if (try? p.computeDistance(&d, to: base)) != nil { out[i]["distance"] = Double(d) }
        }
    }
}
let data = try JSONSerialization.data(withJSONObject: out, options: [])
print(String(data: data, encoding: .utf8)!)
