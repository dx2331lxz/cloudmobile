// The pinned r2 IArtd.aidl starts with the read-only boolean isAlive().
#include <binder/IServiceManager.h>
#include <binder/Parcel.h>
#include <binder/ProcessState.h>
#include <binder/Status.h>
#include <unistd.h>

#include <cstdio>

int main() {
    using namespace android;
    if (getuid() != 1000) return 2;
    ProcessState::self()->startThreadPool();
    const auto manager = defaultServiceManager();
    const String16 name(u"artd");
    if (!manager || manager->checkService(name)) return 3;
    const auto target = manager->waitForService(name);
    const String16 descriptor(u"com.android.server.art.IArtd");
    if (!target || !target->remoteBinder() || target->pingBinder() != OK ||
        target->getInterfaceDescriptor() != descriptor) return 4;
    // Keep the lazy service referenced through the host's PID and capability checks.
    for (int sample = 1; sample <= 2; ++sample) {
        Parcel request, reply;
        binder::Status status;
        int32_t alive = 0;
        if (request.writeInterfaceToken(descriptor) != OK ||
            target->transact(IBinder::FIRST_CALL_TRANSACTION, request, &reply) != OK ||
            status.readFromParcel(reply) != OK || !status.isOk() ||
            reply.readInt32(&alive) != OK || alive != 1 || reply.dataAvail()) return 5;
        printf("IArtd remote client=%d sample=%d isAlive=1\n", getpid(), sample);
        fflush(stdout);
        if (sample == 1 && getchar() != 'y') return 6;
    }
    return 0;
}
