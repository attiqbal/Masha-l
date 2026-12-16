package org.mashal.tablet;

import android.content.Context;
import android.net.nsd.NsdManager;
import android.net.nsd.NsdServiceInfo;
import android.net.wifi.WifiManager;
import android.os.Handler;
import android.os.Looper;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import org.mashal.tablet.core.HubAdvert;

/**
 * Finds Masha'l hubs on the Wi-Fi (mDNS, service type _mashal._tcp) with Android's NsdManager.
 * Results come back on the main thread. Resolving is done one service at a time, because older
 * Android versions refuse a second resolve while one is running.
 */
final class HubFinder {
    interface Listener {
        void onHubs(List<HubAdvert> hubs);
    }

    private final NsdManager nsd;
    private final WifiManager.MulticastLock lock;
    private final Listener listener;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final List<HubAdvert> found = new ArrayList<>();
    private final Deque<NsdServiceInfo> queue = new ArrayDeque<>();
    private boolean resolving;
    private NsdManager.DiscoveryListener discovery;

    HubFinder(Context context, Listener listener) {
        Context app = context.getApplicationContext();
        this.nsd = (NsdManager) app.getSystemService(Context.NSD_SERVICE);
        WifiManager wifi = (WifiManager) app.getSystemService(Context.WIFI_SERVICE);
        // Many tablets drop multicast packets to save power unless an app asks for them.
        this.lock = wifi.createMulticastLock("mashal-find-hub");
        this.lock.setReferenceCounted(false);
        this.listener = listener;
    }

    void start() {
        if (discovery != null) return;
        lock.acquire();
        discovery = new NsdManager.DiscoveryListener() {
            @Override
            public void onStartDiscoveryFailed(String type, int code) {
                main.post(HubFinder.this::stop);
            }

            @Override
            public void onStopDiscoveryFailed(String type, int code) {}

            @Override
            public void onDiscoveryStarted(String type) {}

            @Override
            public void onDiscoveryStopped(String type) {}

            @Override
            public void onServiceFound(NsdServiceInfo info) {
                main.post(() -> {
                    queue.add(info);
                    resolveNext();
                });
            }

            @Override
            public void onServiceLost(NsdServiceInfo info) {
                main.post(() -> {
                    found.removeIf(h -> h.name.equals(info.getServiceName()));
                    listener.onHubs(new ArrayList<>(found));
                });
            }
        };
        nsd.discoverServices(HubAdvert.SERVICE_TYPE, NsdManager.PROTOCOL_DNS_SD, discovery);
    }

    void stop() {
        if (discovery != null) {
            try {
                nsd.stopServiceDiscovery(discovery);
            } catch (IllegalArgumentException ignored) {
                // already stopped
            }
            discovery = null;
        }
        queue.clear();
        if (lock.isHeld()) lock.release();
    }

    @SuppressWarnings("deprecation") // resolveService: its replacement needs Android 14
    private void resolveNext() {
        if (resolving || queue.isEmpty() || discovery == null) return;
        resolving = true;
        nsd.resolveService(queue.poll(), new NsdManager.ResolveListener() {
            @Override
            public void onResolveFailed(NsdServiceInfo info, int code) {
                main.post(() -> {
                    resolving = false;
                    resolveNext();
                });
            }

            @Override
            public void onServiceResolved(NsdServiceInfo info) {
                main.post(() -> {
                    resolving = false;
                    add(info);
                    resolveNext();
                });
            }
        });
    }

    @SuppressWarnings("deprecation") // getHost: its replacement needs Android 14
    private void add(NsdServiceInfo info) {
        InetAddress addr = info.getHost();
        if (!(addr instanceof Inet4Address)) return; // the hub's certificate names IPv4 only
        Map<String, byte[]> txt = info.getAttributes();
        HubAdvert hub;
        try {
            hub = HubAdvert.fromTxt(info.getServiceName(), addr.getHostAddress(), info.getPort(), txt);
        } catch (IllegalArgumentException notAHub) {
            return;
        }
        found.removeIf(h -> h.name.equals(hub.name));
        found.add(hub);
        listener.onHubs(new ArrayList<>(found));
    }
}
