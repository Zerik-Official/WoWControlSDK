#include "core/api/ReadyCheckAPI.h"
#include "core/engine/LuaEngine.h"
#include "core/native/ObjectManager.h"
#include <Windows.h>

namespace
{
    SRWLOCK                 s_lock  = SRWLOCK_INIT;
    CoreAPI::ReadyCheckInfo s_state = {};
}

namespace CoreAPI
{
    namespace ReadyCheck
    {
        ReadyCheckInfo Get()
        {
            AcquireSRWLockShared(&s_lock);
            ReadyCheckInfo info = s_state;
            ReleaseSRWLockShared(&s_lock);
            return info;
        }

        uint64_t TimeLeftMs(const ReadyCheckInfo& info, uint64_t nowMs)
        {
            uint64_t endsAt = info.startedAtMs + info.durationMs;
            return nowMs < endsAt ? endsAt - nowMs : 0;
        }

        void SetStarted(const std::string& initiatorName, bool byPlayer, uint64_t startedAtMs, uint64_t durationMs)
        {
            AcquireSRWLockExclusive(&s_lock);
            s_state = ReadyCheckInfo{ true, false, false, byPlayer, false, initiatorName, startedAtMs, durationMs };
            ReleaseSRWLockExclusive(&s_lock);
        }

        bool SetAnswered(bool ready)
        {
            AcquireSRWLockExclusive(&s_lock);
            bool changed = s_state.pending && !s_state.answered;
            if (changed)
            {
                s_state.answered = true;
                s_state.ready    = ready;
            }
            ReleaseSRWLockExclusive(&s_lock);
            return changed;
        }

        bool MarkWarned()
        {
            AcquireSRWLockExclusive(&s_lock);
            bool changed = s_state.pending && !s_state.warned;
            s_state.warned = true;
            ReleaseSRWLockExclusive(&s_lock);
            return changed;
        }

        ReadyCheckInfo SetFinished()
        {
            AcquireSRWLockExclusive(&s_lock);
            ReadyCheckInfo previous = s_state;
            s_state = ReadyCheckInfo{};
            ReleaseSRWLockExclusive(&s_lock);
            return previous;
        }

        ReadyCheckResult Confirm(bool ready)
        {
            if (!WoW::GetLocalGUID().isValid()) return ReadyCheckResult::NotInWorld;
            ReadyCheckInfo info = Get();
            if (!info.pending) return ReadyCheckResult::NoReadyCheck;
            if (info.byPlayer) return ReadyCheckResult::OwnReadyCheck;
            if (info.answered) return ReadyCheckResult::AlreadyAnswered;
            return LuaEngine::confirmReadyCheck(ready).ok ? ReadyCheckResult::Ok : ReadyCheckResult::Failed;
        }
    }
}
