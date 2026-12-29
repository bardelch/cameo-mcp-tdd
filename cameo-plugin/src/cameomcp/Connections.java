package cameomcp;

import java.io.IOException;
import java.util.concurrent.Executor;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.Semaphore;
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/**
 * The threads that serve requests, and their limits (G-024): how many requests run at once, and how long a client
 * may take to send one or to receive its reply.
 */
final class Connections implements Executor {
    private static final int REQUESTS = 16;
    /** More than requests, for clients whose headers are still arriving and for those being told BUSY. */
    private static final int THREADS = 64;
    private static final long SEND_S = 10;
    private static final long RECEIVE_S = 30;

    private final Semaphore places = new Semaphore(REQUESTS);
    private final ThreadLocal<Watch> current = new ThreadLocal<>();
    private final ScheduledThreadPoolExecutor clock =
            new ScheduledThreadPoolExecutor(1, task -> daemon(task, "cameo-mcp-clock"));
    // No queue: when every thread is taken, execute() throws and the JDK's server closes the connection.
    private final ThreadPoolExecutor threads = new ThreadPoolExecutor(0, THREADS, 60, TimeUnit.SECONDS,
            new SynchronousQueue<>(), task -> daemon(task, "cameo-mcp-http"));

    Connections() {
        clock.setRemoveOnCancelPolicy(true);
    }

    private static Thread daemon(Runnable task, String name) {
        Thread thread = new Thread(task, name);
        thread.setDaemon(true);
        return thread;
    }

    /** The JDK's server calls this when the first bytes of a request are there; the headers are read in the task. */
    @Override
    public void execute(Runnable exchange) {
        threads.execute(() -> {
            Watch watch = new Watch(Thread.currentThread());
            current.set(watch);
            watch.start(SEND_S);
            try {
                exchange.run();
            } finally {
                watch.stop();
                current.remove();
            }
        });
    }

    boolean enter() {
        return places.tryAcquire();
    }

    void leave() {
        places.release();
    }

    /** The whole request is here: from now on its thread may wait for Cameo. */
    void received() throws IOException {
        if (current.get().stop()) {
            throw new IOException("the request took too long to arrive");
        }
    }

    void replying() {
        current.get().start(RECEIVE_S);
    }

    void stop() {
        threads.shutdownNow();
        clock.shutdownNow();
    }

    /** Interrupting a thread that reads from or writes to a socket channel closes the connection. */
    private final class Watch {
        private final Thread thread;
        private ScheduledFuture<?> limit;
        private boolean expired;

        Watch(Thread thread) {
            this.thread = thread;
        }

        synchronized void start(long seconds) {
            stop();
            Object[] self = new Object[1];
            ScheduledFuture<?> mine = clock.schedule(() -> expire(self), seconds, TimeUnit.SECONDS);
            self[0] = mine;
            limit = mine;
        }

        private synchronized void expire(Object[] self) {
            if (limit != null && limit == self[0]) {
                limit = null;
                expired = true;
                Log.say("dropped a client that took too long to send its request or to receive the reply");
                thread.interrupt();
            }
        }

        /** After this the thread is not interrupted any more. True if it has been. */
        synchronized boolean stop() {
            if (limit != null) {
                limit.cancel(false);
                limit = null;
            }
            return expired;
        }
    }
}
