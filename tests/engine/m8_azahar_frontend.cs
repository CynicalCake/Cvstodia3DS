using System;
using System.IO;
using System.Globalization;
using System.Text;
using System.Runtime.InteropServices;
public static class M8Probe {
    const string Core = @"__CORE__";
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    [return: MarshalAs(UnmanagedType.I1)]
    delegate bool Env(uint cmd, IntPtr data);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate void Video(IntPtr data, uint width, uint height, UIntPtr pitch);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate void Audio(short left, short right);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate UIntPtr AudioBatch(IntPtr data, UIntPtr frames);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate void InputPoll();
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate short InputState(uint port, uint device, uint index, uint id);
    [StructLayout(LayoutKind.Sequential)]
    struct GameInfo { public IntPtr Path, Data; public UIntPtr Size; public IntPtr Meta; }
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_set_environment(Env fn);
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_set_video_refresh(Video fn);
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_set_audio_sample(Audio fn);
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_set_audio_sample_batch(AudioBatch fn);
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_set_input_poll(InputPoll fn);
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_set_input_state(InputState fn);
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_init();
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_deinit();
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)]
    [return: MarshalAs(UnmanagedType.I1)]
    static extern bool retro_load_game(ref GameInfo game);
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_unload_game();
    [DllImport(Core, CallingConvention=CallingConvention.Cdecl)] static extern void retro_run();
    static IntPtr save, software, useSd, saveOption, interpreter;
    static string directory, capture;
    static int pixelFormat, frames;
    static short analog;
    static bool quit; static int button = -1;

    static Env env = (cmd, data) => {
        switch (cmd) {
            case 3: Marshal.WriteByte(data, 1); return true;
            case 7: quit = true; return true;
            case 9: case 30: case 31: Marshal.WriteIntPtr(data, save); return true;
            case 10: pixelFormat = Marshal.ReadInt32(data); return pixelFormat == 1;
            case 15:
                string key = Marshal.PtrToStringAnsi(Marshal.ReadIntPtr(data));
                IntPtr value = key == "citra_graphics_api" ? software :
                    key == "citra_use_virtual_sd" ? useSd :
                    key == "citra_use_cpu_jit" ? interpreter :
                    key == "citra_use_libretro_save_path" ? saveOption : IntPtr.Zero;
                Marshal.WriteIntPtr(data, IntPtr.Size, value);
                return value != IntPtr.Zero;
            case 16: return true;
            case 17: Marshal.WriteByte(data, 0); return true;
            case 18: return true;
            case 37: return true;
            case 52: Marshal.WriteInt32(data, 0); return true;
            default: return false;
        }
    };
    static InputPoll poll = () => {};
    static InputState input = (port, device, index, id) => {
        if (port == 0 && device == 5 && index == 0 && id == 0) return analog;
        return (short)(port == 0 && device == 1 && id == button ? 1 : 0);
    };
    static Audio audio = (left, right) => {};
    static AudioBatch batch = (data, count) => count;
    static Video video = (data, width, height, pitch) => {
        if (data == IntPtr.Zero || data == new IntPtr(-1)) return;
        ++frames;
        if (capture == null || pixelFormat != 1) return;
        int stride = checked((int)pitch.ToUInt64());
        using (var writer = new BinaryWriter(File.Create(Path.Combine(directory, capture + ".bmp")))) {
            uint size = width * height * 4;
            writer.Write((ushort)0x4d42); writer.Write(54 + size); writer.Write(0); writer.Write(54);
            writer.Write(40); writer.Write((int)width); writer.Write(-(int)height);
            writer.Write((ushort)1); writer.Write((ushort)32); writer.Write(0); writer.Write(size);
            writer.Write(0); writer.Write(0); writer.Write(0); writer.Write(0);
            var row = new byte[width * 4];
            for (int y = 0; y < height; ++y) {
                Marshal.Copy(IntPtr.Add(data, y * stride), row, 0, row.Length);
                writer.Write(row);
            }
        }
        capture = null;
    };
    static void Tick(int n) { for (int i = 0; i < n && !quit; ++i) retro_run(); }
    static void Snapshot(string name) {
        capture = name;
        for (int i = 0; i < 480 && capture != null && !quit; ++i) retro_run();
        if (capture != null) throw new InvalidOperationException("Capture timed out: " + name);
    }
    const int A = 8, B = 0, Y = 1, Start = 3, Up = 4, Down = 5, X = 9;
    static string trace;
    static string[] last;

    static string[] State() {
        if (!File.Exists(trace)) return last;
        using (var stream = new FileStream(trace, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) {
            int length = (int)Math.Min(stream.Length, 4096);
            stream.Seek(-length, SeekOrigin.End);
            byte[] bytes = new byte[length];
            int count = stream.Read(bytes, 0, length);
            string[] lines = Encoding.UTF8.GetString(bytes, 0, count).Split('\n');
            for (int i = lines.Length - 2; i >= 0; --i) {
                string[] row = lines[i].TrimEnd('\r').Split(',');
                if (row.Length == 32 && long.TryParse(row[0], out _)) return last = row;
            }
        }
        return last;
    }

    static int N(int index) { return int.Parse(State()[index], CultureInfo.InvariantCulture); }
    static double Feet() { return double.Parse(State()[8], CultureInfo.InvariantCulture); }
    static double Velocity() { return double.Parse(State()[28], CultureInfo.InvariantCulture); }

    static void Check(bool condition, string name) {
        if (!condition) throw new InvalidOperationException(name + ": " + (last == null ? "sin traza" : string.Join(",", last)));
    }

    static void Until(Func<bool> condition, string name, int limit = 240) {
        for (int i = 0; i < limit && !quit; ++i) {
            if (condition()) return;
            Tick(1);
        }
        Check(condition(), name);
    }

    static void Tap(int key) {
        button = key;
        Tick(2);
        button = -1;
        Tick(2);
    }

    static void Walk(double goal) {
        for (int attempt = 0; attempt < 6; ++attempt) {
            double distance = goal - Feet();
            if (Math.Abs(distance) <= 9 && N(29) == 1) return;
            int sign = Math.Sign(distance);
            analog = (short)(sign * 32767);
            if (Math.Abs(distance) > 24)
                Until(() => (goal - Feet()) * sign <= 15, "mover hacia " + goal, 300);
            else
                Until(() => Velocity() * sign >= 45, "ajustar posicion hacia " + goal, 15);
            analog = 0;
            Tick(32);
        }
        Check(Math.Abs(goal - Feet()) <= 9 && N(29) == 1, "llegar a " + goal);
    }

    static void Mark(string name) {
        Snapshot(name);
        Console.WriteLine(name + "," + string.Join(",", State()));
    }

    static void Enter(string room) {
        Tap(Up);
        Until(() => State()[2] == room, "cruzar a " + room, 600);
        Tick(6);
    }

    static void Inventory(bool full) {
        Tap(Start);
        Check(N(3) == 1, "pausa");
        int step = N(1);
        analog = 32767; Tick(18); analog = 0;
        Check(N(1) == step, "simulacion congelada en pausa");
        Tap(Down); Tap(A);
        Check(N(3) == 2 && N(1) == step, "simulacion congelada en inventario");
        Tap(A);
        Check(N(7) == (full ? 5 : 4) && N(13) == (full ? 1 : 0) && N(11) == 5, "resultado del vial");
        Mark(full ? "03-vial-vida-llena" : "12-vial-curacion");
        Tap(B); Tap(B);
        Check(N(3) == 0, "continuar");
    }

    static void Attack(int target, bool capturePhases) {
        button = Y;
        Until(() => N(20) == 2, "inicio de ataque", 25);
        button = -1;
        if (capturePhases) Mark("08-ataque-preparacion");
        Until(() => N(20) == 3, "fase activa", 30);
        Check(N(16) == 6 && N(12) == target, "impacto y cuadro activo");
        int frame = N(17);
        if (capturePhases) {
            Mark("09-ataque-impacto-1");
            Until(() => N(20) == 3 && N(17) != frame, "cambio de cuadro dentro del impacto", 8);
            Mark("10-ataque-impacto-2");
            Until(() => N(20) == 4, "recuperacion", 16);
            Mark("11-ataque-recuperacion");
        }
        if (target > 0) {
            Until(() => N(18) == 10, "aviso del vigia", 80);
            if (capturePhases) Mark("11a-avisando");
            Until(() => N(18) == 11, "golpe del vigia", 80);
            if (capturePhases) Mark("11b-contraataque");
        }
        Tick(42);
        Check(N(12) == target, "un solo impacto por ataque");
    }

    static void Leave() {
        Tap(Start); Tap(Up); Mark("20-salir-seleccionado");
        Tap(A);
        Until(() => State()[31] == "exit", "salida solicitada");
        Console.WriteLine("21-salida," + string.Join(",", State()));
        Tick(60);
    }

    static void Restart() {
        Tap(Start); Tap(Down); Tap(Down); Tap(A);
        Until(() => N(0) == 2, "carga durante el reinicio", 600);
        Check(N(0) == 2 && N(11) == 5 && N(14) == 0 && N(15) == 0, "reinicio");
        Mark("18-reinicio");
    }

    static void VerifyRespawn(double startExit) {
        Walk(130); Check(N(13) == 1, "vial reaparece");
        Walk(startExit); Enter("galeria"); Check(N(12) == 3, "vigia reaparece");
        Mark("19-reapariciones");
    }

    static void Scenario(string root, bool flat, bool resetExit) {
        double west = flat ? 52 : 48, east = flat ? 268 : 396, startExit = flat ? 268 : 376;
        double vigil = flat ? 176 : 224;
        Tick(120); Snapshot("00-arranque");
        Until(() => State() != null, "arranque sin traza", 420);
        Check(N(0) == 1 && State()[2] == "atrio" && N(11) == 5, "aparicion");
        Mark("01-atrio");
        if (resetExit) {
            Walk(startExit); Enter("galeria");
            Walk(vigil - 31);
            Attack(2, false);
            Check(N(11) == 4, "contraataque previo al reinicio");
            Restart();
            VerifyRespawn(startExit);
            Leave();
            return;
        }
        Tap(A); Tick(52);
        Walk(130);
        Check(N(13) == 1, "recoger vial al cruzar");
        Mark("02-vial-recogido");
        Inventory(true);
        Walk(startExit);
        string cvco = Path.Combine(root, "Azahar", "sdmc", "3ds", "cvstodia-m8", "rooms", "galeria", "room.cvco");
        File.Move(cvco, cvco + ".test");
        try {
            Tap(Up);
            Until(() => State()[27] == "rooms/galeria/room.cvco", "error con CVCO ausente");
            Check(State()[2] == "atrio" && N(11) == 5 && N(13) == 1, "estado intacto al fallar");
            Mark("04-destino-ausente");
        } finally {
            File.Move(cvco + ".test", cvco);
        }
        Enter("galeria"); Mark("05-galeria");
        Walk(west); Enter("atrio"); Mark("06-ida-y-vuelta");
        Walk(startExit); Enter("galeria");
        Walk(east); Tap(Up);
        Check(State()[2] == "galeria" && N(7) == 1, "puerta cerrada");
        Mark("07-galeria-puerta-cerrada");
        Walk(vigil + 31);
        Tap(X); Check(N(6) == 1, "diagnostico");
        Attack(2, true);
        Check(N(11) == 4, "primer contraataque");
        Walk(west); Enter("atrio");
        Check(N(11) == 4 && N(13) == 1, "vida reducida y vial conservados");
        Walk(startExit); Enter("galeria");
        Check(N(11) == 4 && N(12) == 2, "encuentro y vida reducida conservados");
        Mark("11c-regreso-con-dano");
        Walk(vigil - 55); Walk(vigil - 31);
        Attack(1, false);
        Check(N(11) == 3, "segundo contraataque");
        Inventory(false);
        Attack(0, false); Mark("13-enemigo-derrotado");
        Walk(flat ? 224 : 276);
        Check(N(14) == 1, "llave recogida");
        Mark("14-galeria-llave");
        Walk(east); Enter("refugio");
        Check(N(0) == 1 && N(15) == 1 && N(14) == 1 && N(13) == 0, "victoria en una sola sesion");
        Mark("15-refugio-victoria");
        Walk(west); Enter("galeria");
        Check(N(12) == 0 && N(14) == 1 && N(15) == 1, "regreso con vigia derrotado");
        Mark("16-galeria-regreso");
        Walk(west); Enter("atrio");
        Check(N(11) == 5 && N(13) == 0 && N(14) == 1, "regreso con estado intacto");
        Mark("17-atrio-regreso");
        Restart();
        VerifyRespawn(startExit);
        Leave();
        Console.WriteLine("Frames: {0}; solicitud de cierre libretro: {1}", frames, quit);
    }

    public static void Run(string root, string executable, bool flat, bool disableJit, bool resetExit) {
        frames = 0;
        last = null;
        capture = null;
        quit = false;
        analog = 0;
        button = -1;
        directory = root;
        trace = Path.Combine(root, "Azahar", "sdmc", "3ds", "cvstodia-m8", "m8-run.csv");
        save = Marshal.StringToCoTaskMemUTF8(root);
        software = Marshal.StringToCoTaskMemUTF8("Software");
        useSd = Marshal.StringToCoTaskMemUTF8("enabled");
        saveOption = Marshal.StringToCoTaskMemUTF8("LibRetro Default");
        interpreter = disableJit ? Marshal.StringToCoTaskMemUTF8("disabled") : IntPtr.Zero;
        retro_set_environment(env); retro_set_video_refresh(video); retro_set_audio_sample(audio);
        retro_set_audio_sample_batch(batch); retro_set_input_poll(poll); retro_set_input_state(input);
        retro_init();
        GameInfo game = new GameInfo { Path = Marshal.StringToCoTaskMemUTF8(executable) };
        try {
            if (!retro_load_game(ref game)) throw new InvalidOperationException("retro_load_game failed");
            try { Scenario(root, flat, resetExit); }
            finally { retro_unload_game(); }
        } finally {
            retro_deinit();
            foreach (IntPtr pointer in new[] {save, software, useSd, saveOption, interpreter, game.Path}) Marshal.FreeCoTaskMem(pointer);
        }
    }
}
