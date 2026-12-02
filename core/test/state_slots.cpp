// Saved states on the host (KairoST#97): runs a floppy, saves a state, runs on and saves another,
// then loads the first and checks the machine is back where it was saved.
//
// Usage: state_slots <tos image> <work folder> <floppy image> <monitor> <frames before the first save>
//                    <frames between the saves>
//
// The run is fixed (seed 1, no input), so from the first state the machine must draw what it drew
// after that save, frame for frame, all the way to the second save. Prints one line per check and
// writes the pictures to <work folder> as BMPs: saved-1, saved-2, loaded-1 and, after the frames
// between the saves, replayed-2. Exits 1 when a check fails or the machine stops.

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>

#include "st_machine.h"

using kairost::Config;
using kairost::StMachine;

namespace {

int fail(const std::string &message) {
    std::fprintf(stderr, "FAIL: %s\n", message.c_str());
    return 1;
}

uint64_t hash(const uint8_t *data, size_t size) {
    uint64_t value = 1469598103934665603ull;
    for (size_t i = 0; i < size; ++i) value = (value ^ data[i]) * 1099511628211ull;
    return value;
}

void write_bmp(const std::string &path, const uint8_t *rgba, uint32_t width, uint32_t height) {
    const uint32_t row = width * 3 + (4 - width * 3 % 4) % 4;
    const uint32_t size = 54 + row * height;
    std::vector<uint8_t> file(size, 0);
    auto put32 = [&](size_t at, uint32_t value) {
        for (int i = 0; i < 4; ++i) file[at + i] = uint8_t(value >> (8 * i));
    };
    file[0] = 'B';
    file[1] = 'M';
    put32(2, size);
    put32(10, 54);
    put32(14, 40);
    put32(18, width);
    put32(22, height);
    file[26] = 1;
    file[28] = 24;
    put32(34, row * height);
    for (uint32_t y = 0; y < height; ++y) {
        const uint8_t *in = rgba + size_t(height - 1 - y) * width * 4;
        uint8_t *out = file.data() + 54 + size_t(y) * row;
        for (uint32_t x = 0; x < width; ++x, in += 4) {
            *out++ = in[2];
            *out++ = in[1];
            *out++ = in[0];
        }
    }
    std::ofstream(path, std::ios::binary).write(reinterpret_cast<const char *>(file.data()), std::streamsize(file.size()));
}

struct Shot {
    uint64_t hash;
    std::vector<uint8_t> rgba;
    uint32_t width, height;
};

} // namespace

int main(int argc, char **argv) {
    const std::string usage = "usage: state_slots <tos image> <work folder> <floppy image> <monitor> <frames before> "
                              "<frames between> [--snapshots <frames>] [--load <state>]";
    if (argc < 7) return fail(usage);
    // --snapshots <n>: after each of the first n frames of the run after the first save and of the
    // replay, save a state (snap-run-<frame> and snap-replay-<frame>); a save runs a frame, the same
    // in both, so the two runs stay alike. The first frame whose two states differ names what a load
    // did not restore.
    long snapshots = 0;
    // --load <state>: load this file in place of the first save, such as the first save of an
    // earlier run in an older build's layout (a state an earlier release saved).
    std::string load_instead;
    for (int i = 7; i < argc; ++i) {
        const std::string option = argv[i];
        if (option == "--snapshots" && i + 1 < argc) snapshots = std::atol(argv[++i]);
        else if (option == "--load" && i + 1 < argc) load_instead = argv[++i];
        else return fail(usage);
    }
    Config config;
    config.tos = argv[1];
    config.home = argv[2];
    config.floppy[kairost::kDriveA] = argv[3];
    config.monitor = argv[4];
    config.seed = 1;
    const long before = std::atol(argv[5]);
    const long between = std::atol(argv[6]);
    const std::string work = argv[2];

    std::string error;
    auto machine = StMachine::create(config, error);
    if (!machine) return fail("could not start: " + error);
    std::vector<int16_t> audio(48000 * 2);
    auto shot = [&](const char *name) {
        uint32_t width, height;
        const uint8_t *rgba = machine->picture(width, height);
        Shot taken{hash(rgba, size_t(width) * height * 4), std::vector<uint8_t>(rgba, rgba + size_t(width) * height * 4), width, height};
        write_bmp(work + "/" + name + ".bmp", rgba, width, height);
        return taken;
    };
    auto run = [&](long frames, std::vector<uint64_t> *hashes) -> bool {
        for (long i = 0; i < frames; ++i) {
            if (!machine->run_frame(error)) return false;
            while (machine->read_audio(audio.data(), uint32_t(audio.size() / 2)) > 0) {}
            if (hashes) {
                uint32_t width, height;
                const uint8_t *rgba = machine->picture(width, height);
                hashes->push_back(hash(rgba, size_t(width) * height * 4));
            }
        }
        return true;
    };

    const std::string first = work + "/slot1.state", second = work + "/slot2.state";
    if (!run(before, nullptr)) return fail("stopped before the first save: " + error);
    if (!machine->save_state(first, error)) return fail("first save: " + error);
    if (snapshots > 0) {
        for (const char *run_name : {"run", "replay"}) {
            if (std::string(run_name) == "replay" && !machine->load_state(first, error)) return fail("load: " + error);
            for (long frame = 1; frame <= snapshots; ++frame) {
                if (!run(1, nullptr)) return fail(std::string("stopped in the ") + run_name + ": " + error);
                const std::string snap = work + "/snap-" + run_name + "-" + std::to_string(frame) + ".state";
                if (!machine->save_state(snap, error)) return fail("snapshot: " + error);
            }
        }
        std::printf("wrote %ld snapshots of each run\n", snapshots);
        return 0;
    }
    const Shot saved1 = shot("saved-1");
    std::vector<uint64_t> original;
    if (!run(between, &original)) return fail("stopped between the saves: " + error);
    if (!machine->save_state(second, error)) return fail("second save: " + error);
    const Shot saved2 = shot("saved-2");

    if (!machine->load_state(load_instead.empty() ? first : load_instead, error)) return fail("load: " + error);
    const Shot loaded1 = shot("loaded-1");
    std::vector<uint64_t> replay;
    if (!run(between, &replay)) return fail("stopped after the load: " + error);
    shot("replayed-2");

    int failures = 0;
    auto check = [&](const char *what, bool ok) {
        std::printf("%s %s\n", ok ? "PASS" : "FAIL", what);
        if (!ok) ++failures;
    };
    std::printf("saved-1 %016llx saved-2 %016llx loaded-1 %016llx\n", (unsigned long long) saved1.hash,
                (unsigned long long) saved2.hash, (unsigned long long) loaded1.hash);
    check("the two saves hold different pictures", saved1.hash != saved2.hash);
    check("the first state loads its own picture", loaded1.hash == saved1.hash);
    long first_difference = -1;
    for (size_t i = 0; i < original.size() && first_difference < 0; ++i)
        if (original[i] != replay[i]) first_difference = long(i);
    if (first_difference >= 0) std::printf("the replay first differs %ld frames after the load\n", first_difference + 1);
    check("from the first state the machine draws what it drew after that save", first_difference < 0);
    return failures ? 1 : 0;
}
