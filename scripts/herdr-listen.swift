// One local utterance per invocation. No microphone samples leave memory.
import AppKit
import AVFoundation
import Foundation
import Speech

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

func record() throws -> AVAudioPCMBuffer? {
    let engine = AVAudioEngine()
    let input = engine.inputNode
    let format = input.outputFormat(forBus: 0)
    let rate = format.sampleRate
    guard rate > 0, format.channelCount > 0, !format.isInterleaved,
          let audio = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(rate * 30)),
          let dst = audio.floatChannelData else { fail("No microphone input.") }
    let done = DispatchSemaphore(value: 0)
    var lastVoice = 0
    var finished = false
    input.installTap(onBus: 0, bufferSize: 2048, format: format) { chunk, _ in
        guard !finished, let src = chunk.floatChannelData else { return }
        let start = Int(audio.frameLength)
        let count = min(Int(chunk.frameLength), Int(audio.frameCapacity) - start)
        for channel in 0..<Int(format.channelCount) {
            dst[channel].advanced(by: start).update(from: src[channel], count: count)
        }
        audio.frameLength += AVAudioFrameCount(count)
        let samples = UnsafeBufferPointer(start: src[0], count: count)
        if samples.reduce(Float(0), { $0 + $1 * $1 }) > Float(count) * 0.00004 {
            lastVoice = start + count
        }
        let quiet = Double(start + count - lastVoice) / rate
        if quiet >= (lastVoice == 0 ? 7.0 : 1.5) || audio.frameLength == audio.frameCapacity {
            finished = true
            done.signal()
        }
    }
    engine.prepare()
    // Finish the cue before the microphone can count it as speech.
    if let cue = NSSound(named: "Tink"), cue.play() {
        Thread.sleep(forTimeInterval: cue.duration)
    }
    try engine.start()
    FileHandle.standardError.write(Data("Listening…\n".utf8))
    let status = done.wait(timeout: .now() + 32)
    engine.stop()
    input.removeTap(onBus: 0)
    guard status == .success else { fail("Microphone timed out.") }
    // Do not submit a truncated utterance.
    return lastVoice > 0 && audio.frameLength < audio.frameCapacity ? audio : nil
}

func transcribe(_ buffer: AVAudioPCMBuffer, locale: Locale) async throws -> String {
    let model = SpeechTranscriber(locale: locale, preset: .transcription)
    guard let format = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [model]),
          let converter = AVAudioConverter(from: buffer.format, to: format),
          let converted = AVAudioPCMBuffer(pcmFormat: format,
              frameCapacity: AVAudioFrameCount(31 * format.sampleRate)) else {
        fail("Unsupported audio format.")
    }
    var consumed = false
    var error: NSError?
    let result = converter.convert(to: converted, error: &error) { _, status in
        status.pointee = consumed ? .endOfStream : .haveData
        defer { consumed = true }
        return consumed ? nil : buffer
    }
    guard result != .error else { fail("Audio conversion failed.") }
    let analyzer = SpeechAnalyzer(modules: [model])
    let inputs = AsyncStream<AnalyzerInput> { stream in
        stream.yield(AnalyzerInput(buffer: converted))
        stream.finish()
    }
    _ = try await analyzer.analyzeSequence(inputs)
    try await analyzer.finalizeAndFinishThroughEndOfInput()
    var words = ""
    for try await segment in model.results { words += String(segment.text.characters) }
    return words
}

do {
    guard let locale = await SpeechTranscriber.supportedLocale(equivalentTo: Locale(identifier: "ja-JP")),
          await SpeechTranscriber.installedLocales.contains(locale) else {
        fail("Install Japanese speech recognition on this Mac first.")
    }
    let input: AVAudioPCMBuffer?
    if CommandLine.arguments.count == 2 {
        let file = try AVAudioFile(forReading: URL(fileURLWithPath: CommandLine.arguments[1]))
        guard file.length > 0, Double(file.length) <= file.processingFormat.sampleRate * 30 else {
            fail("Expected a short audio file (up to 30 seconds).")
        }
        input = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: AVAudioFrameCount(file.length))
        if let input { try file.read(into: input) }
    } else if CommandLine.arguments.count == 1 {
        guard await AVCaptureDevice.requestAccess(for: .audio) else {
            fail("Allow microphone access for the terminal in System Settings.")
        }
        input = try record()
    } else {
        fail("Expected at most one audio file.")
    }
    if let input { print(try await transcribe(input, locale: locale)) }
} catch {
    fail("Japanese speech recognition failed.")
}
