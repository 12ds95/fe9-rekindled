// SPDX-License-Identifier: GPL-2.0-or-later
// Run against the patched Dolphin tree, including Dolphin's own BlockingLoop.
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>

#include "Common/BlockingLoop.h"
#include "VideoCommon/FE09FifoTransition.h"

using namespace std::chrono_literals;

static void Check(bool ok)
{
  if (!ok)
    std::abort();
}

int main()
{
  std::atomic<std::uint32_t> reads{0}, distance{0x01234560};
  const auto unexpected = [] { std::abort(); };
  FE09FifoGuard::Update(reads, unexpected, [&] {
    FE09FifoGuard::WriteHalf(distance, false, 0x89ff, 0xffe0);
    Check(distance == 0x012389e0);
    FE09FifoGuard::WriteHalf(distance, true, 0xfc56, 0x03ff);
    Check(distance == 0x005689e0);
  }, unexpected);
  Check(reads == 0 && distance == 0x005689e0);

  Common::BlockingLoop loop;
  Common::Event entered, finish;
  std::atomic<bool> armed{false};
  std::atomic<int> result{1};
  loop.Prepare();
  std::thread gpu([&] {
    loop.Run([&] {
      if (!reads.load(std::memory_order_acquire) || !distance.load() || !armed.exchange(false))
        return;
      entered.Set();  // Between admission and the distance check in RunGpuLoop.
      Check(finish.WaitFor(2s));
      const int remaining = static_cast<int>(distance.load()) - 32;
      if (remaining >= 0)
        distance.fetch_sub(32);
      result = remaining;
    }, 1);
  });
  loop.Wait();
  constexpr int trials = 10000;
  for (int n = 0; n < trials; ++n)
  {
    for (bool guarded : {false, true})
    {
      result = 1;
      distance = 32;
      reads = 1;
      armed = true;
      loop.Wakeup();
      Check(entered.WaitFor(2s));
      const auto rewrite = [&] { FE09FifoGuard::WriteHalf(distance, false, 0, 0xffe0); };
      if (guarded)
      {
        FE09FifoGuard::Update(reads, [&] {
          Check(!reads && distance == 32);
          finish.Set();
          loop.Wakeup();
          loop.Wait();
        }, [&] {
          Check(!reads && result == 0 && distance == 0);
          rewrite();
        }, [&] {
          Check(reads == 1);
          loop.Wakeup();
        });
      }
      else
      {
        rewrite();
        finish.Set();
        loop.Wakeup();
      }
      loop.Wait();
      Check(result == (guarded ? 0 : -32));
    }
  }

  // Timeout polling can run a payload even while IsDone() is true.
  distance = 32;
  armed = true;
  Check(entered.WaitFor(2s) && loop.IsDone());
  reads = 0;
  result = 1;
  loop.Wakeup();
  Check(!loop.IsDone());
  finish.Set();
  loop.WaitYield(100ms, [] {});
  Check(result == 0 && distance == 0);
  loop.Stop();
  gpu.join();
  std::printf("%d forced underflows without guard, 0 with guard. Polling barrier and masks OK.\n",
              trials);
}
