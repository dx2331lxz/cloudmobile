/* Diagnostic JAR only. No reference to this class belongs in the product or a client. */
package com.android.server;

import android.system.ErrnoException;
import com.android.net.module.util.IBlob;
import com.android.net.module.util.IBpfMap;
import com.android.testutils.TestBpfMap;
import java.util.HashMap;

/** One store per r2 pin name in this SystemServer class loader. */
public final class OfflineMaps {
    private OfflineMaps() {}

    private static final class Table<K extends IBlob, V extends IBlob> {
        final Class<K> key;
        final Class<V> value;
        final TestBpfMap<K, V> data = new TestBpfMap<>();

        Table(Class<K> key, Class<V> value) {
            this.key = key;
            this.value = value;
        }
    }

    private static final HashMap<String, Table<?, ?>> TABLES = new HashMap<>();
    private static final String PREFIX = "/sys/fs/bpf/netd_shared/map_netd_";

    // Keep the checked exception contract of the original factory calls.
    @SuppressWarnings("unchecked")
    public static synchronized <K extends IBlob, V extends IBlob> IBpfMap<K, V> open(
            String path, Class<K> key, Class<V> value) throws ErrnoException {
        if (!path.startsWith(PREFIX) || key == null || value == null) {
            throw new IllegalArgumentException("Unexpected offline map request");
        }
        String name = path.substring(PREFIX.length());
        switch (name) {
            case "configuration_map": case "uid_owner_map": case "uid_permission_chunk_map":
            case "cookie_tag_map": case "data_saver_enabled_map": case "ingress_discard_map":
            case "local_net_access_map": case "local_net_uid_host_allowlist_map":
            case "local_net_cache_generation_id_map": case "l4s_accecn_enabled_map":
            case "loopback_permission_enabled_map": case "uid_counterset_map":
            case "stats_map_A": case "stats_map_B": case "app_uid_stats_map":
            case "iface_stats_map": case "iface_index_name_map":
                break;
            default:
                throw new IllegalArgumentException("Unexpected offline table " + name);
        }
        OfflineMapRuntime.check();
        Table<?, ?> table = TABLES.get(path);
        boolean first = table == null;
        if (first) {
            table = new Table<>(key, value);
            TABLES.put(path, table);
        }
        if (table.key != key || table.value != value) {
            throw new IllegalStateException("Conflicting schema for " + name);
        }
        OfflineMapRuntime.report(name, first);
        // The type tokens were compared by identity while holding the class lock.
        return (IBpfMap<K, V>) table.data;
    }
}
