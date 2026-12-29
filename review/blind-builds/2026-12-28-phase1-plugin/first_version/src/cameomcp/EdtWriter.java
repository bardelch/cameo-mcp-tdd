package cameomcp;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Supplier;
import javax.swing.SwingUtilities;

/**
 * Runs a write on the Swing thread and waits at most 25 s for it (G-008). The task and the waiting thread
 * each try to claim the write; whoever is first decides whether it runs.
 */
final class EdtWriter {
    private static final long LIMIT_S = 25;

    private volatile boolean stopped;

    void stop() {
        stopped = true;
    }

    <T> T run(Supplier<T> write) {
        AtomicBoolean claim = new AtomicBoolean();
        CompletableFuture<T> result = new CompletableFuture<>();
        SwingUtilities.invokeLater(() -> {
            if (stopped || !claim.compareAndSet(false, true)) {
                return;
            }
            try {
                result.complete(write.get());
            } catch (Throwable failure) {
                result.completeExceptionally(failure);
            }
        });
        try {
            return result.get(LIMIT_S, TimeUnit.SECONDS);
        } catch (TimeoutException e) {
            throw ApiError.timeout(!claim.compareAndSet(false, true));
        } catch (InterruptedException e) {
            // Only close() interrupts: cancel what has not started.
            Thread.currentThread().interrupt();
            throw ApiError.timeout(!claim.compareAndSet(false, true));
        } catch (ExecutionException e) {
            if (e.getCause() instanceof RuntimeException cause) {
                throw cause;
            }
            if (e.getCause() instanceof Error cause) {
                throw cause;
            }
            throw new IllegalStateException(e.getCause());
        }
    }
}
