// Fills Tretlager's Wine desktop with the Zwift window (two or more monitors, docs/virtual-desktop.md).
// Inside a Wine virtual desktop Wine draws Zwift's Windows caption and frame itself, and Zwift
// keeps the size it chose at the start. This removes caption and frame and sizes the window to
// the whole desktop, so it looks like the direct start: Zwift full size, no title bar.
// Waits up to `seconds` (argument, default 120) for the window; exit code 0 = done, 1 = no window.
using System;
using System.Runtime.InteropServices;
using System.Threading;

class ZwiftFill
{
    const int GWL_STYLE = -16;
    const long WS_CAPTION = 0x00C00000, WS_THICKFRAME = 0x00040000, WS_SYSMENU = 0x00080000,
               WS_MINIMIZEBOX = 0x00020000, WS_MAXIMIZEBOX = 0x00010000;
    const uint SWP_NOZORDER = 0x0004, SWP_FRAMECHANGED = 0x0020, SWP_NOACTIVATE = 0x0010;

    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr FindWindow(string cls, string title);
    [DllImport("user32.dll")] static extern IntPtr GetWindowLongPtr(IntPtr h, int i);
    [DllImport("user32.dll")] static extern IntPtr SetWindowLongPtr(IntPtr h, int i, IntPtr v);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hgt, uint f);
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int i);

    static int Main(string[] args)
    {
        int seconds = args.Length > 0 ? int.Parse(args[0]) : 120;
        IntPtr z = IntPtr.Zero;
        for (int i = 0; i < seconds && z == IntPtr.Zero; i++)
        {
            z = FindWindow(null, "Zwift");
            if (z == IntPtr.Zero) Thread.Sleep(1000);
        }
        if (z == IntPtr.Zero) return 1;
        long style = GetWindowLongPtr(z, GWL_STYLE).ToInt64();
        style &= ~(WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX);
        SetWindowLongPtr(z, GWL_STYLE, new IntPtr(style));
        int w = GetSystemMetrics(0), h = GetSystemMetrics(1);  // SM_CXSCREEN, SM_CYSCREEN: the desktop
        SetWindowPos(z, IntPtr.Zero, 0, 0, w, h, SWP_NOZORDER | SWP_FRAMECHANGED | SWP_NOACTIVATE);
        Console.WriteLine("filled " + w + "x" + h);
        return 0;
    }
}
