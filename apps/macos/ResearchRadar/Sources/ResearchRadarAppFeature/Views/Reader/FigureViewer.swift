import AppKit
import SwiftUI

struct FigureViewer: View {
    let figure: PaperFiguresModel.Figure
    let localization: LocalizationStore
    @Environment(\.dismiss) private var dismiss
    @State private var original: NSImage?
    @State private var scroll = NSScrollView()

    var body: some View {
        VStack(spacing: 10) {
            HStack {
                zoomButton("minus", "graph.zoom_out", factor: 1 / 1.5)
                zoomButton("plus", "graph.zoom_in", factor: 1.5)
                Button { scroll.magnification = 1 } label: { Image(systemName: "arrow.down.right.and.arrow.up.left") }
                    .help(localization.text("paper.fit")).accessibilityLabel(localization.text("paper.fit"))
                Spacer()
                Button { dismiss() } label: { Image(systemName: "xmark") }
                    .keyboardShortcut(.cancelAction)
                    .accessibilityLabel(localization.text("action.close"))
            }
            GeometryReader { geo in
                FigureViewport(scroll: scroll, image: original ?? figure.image, viewport: geo.size)
                    .accessibilityLabel(figure.content.displayCaption)
            }
            Text(figure.content.displayCaption).font(.radar(13)).lineLimit(3).textSelection(.enabled)
        }
        .padding()
        .frame(minWidth: 420, idealWidth: 760, minHeight: 340, idealHeight: 560)
        .presentationSizing(.fitted)
        .task {
            // A legacy, missing or changed original leaves the working preview in place.
            let load = figure.loadOriginal
            let job = Task.detached(priority: .userInitiated) { try? load() }
            let data = await withTaskCancellationHandler { await job.value } onCancel: { job.cancel() }
            if !Task.isCancelled, let data { original = NSImage(data: data) }
        }
    }

    private func zoomButton(_ icon: String, _ key: String, factor: CGFloat) -> some View {
        Button {
            let scale = min(scroll.maxMagnification, max(1, scroll.magnification * factor))
            let rect = scroll.documentVisibleRect
            scroll.setMagnification(scale, centeredAt: CGPoint(x: rect.midX, y: rect.midY))
        } label: { Image(systemName: icon) }
        .help(localization.text(key)).accessibilityLabel(localization.text(key))
    }
}

/// AppKit owns pinch, wheel scrolling and the visible region, including during an image swap.
private struct FigureViewport: NSViewRepresentable {
    let scroll: NSScrollView
    let image: NSImage
    let viewport: CGSize

    func makeNSView(context: Context) -> NSScrollView {
        scroll.drawsBackground = false
        scroll.contentView = CenteredClip()
        scroll.contentView.drawsBackground = false
        scroll.allowsMagnification = true
        scroll.minMagnification = 1
        scroll.maxMagnification = 6
        let view = DraggableImage()
        view.imageScaling = .scaleProportionallyUpOrDown
        scroll.documentView = view
        return scroll
    }

    func updateNSView(_ scroll: NSScrollView, context: Context) {
        guard let view = scroll.documentView as? NSImageView else { return }
        view.image = image
        let factor = min(viewport.width / image.size.width, viewport.height / image.size.height)
        view.setFrameSize(CGSize(width: image.size.width * factor, height: image.size.height * factor))
    }

    private final class CenteredClip: NSClipView {
        override func constrainBoundsRect(_ proposed: NSRect) -> NSRect {
            var rect = super.constrainBoundsRect(proposed)
            guard let doc = documentView else { return rect }
            if rect.width > doc.frame.width { rect.origin.x = (doc.frame.width - rect.width) / 2 }
            if rect.height > doc.frame.height { rect.origin.y = (doc.frame.height - rect.height) / 2 }
            return rect
        }
    }

    private final class DraggableImage: NSImageView {
        override func mouseDown(with event: NSEvent) {}
        override func mouseDragged(with event: NSEvent) {
            guard let scroll = enclosingScrollView else { return }
            let clip = scroll.contentView
            var rect = clip.bounds
            rect.origin.x -= event.deltaX / scroll.magnification
            rect.origin.y += event.deltaY / scroll.magnification
            clip.scroll(to: clip.constrainBoundsRect(rect).origin)
            scroll.reflectScrolledClipView(clip)
        }
    }
}
