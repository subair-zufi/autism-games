import { Link, useLocation } from 'react-router-dom'
import { analytics } from '../services/analytics'
import { useAuth } from '../state/auth'
import { useHeldRecords, useOnline } from '../state/connection'

/**
 * Says so when something stands between the child's play and the study's data.
 *
 * Every one of these used to happen silently: an expired login, a dropped
 * connection, a record the server would not take. Renders nothing when all is
 * well, and is only ever shown on trainer screens — never over a game.
 */
export function RecordingStatus() {
  const loginExpired = useAuth((s) => s.loginExpired)
  const online = useOnline()
  const { waiting, refused, recount } = useHeldRecords()
  const location = useLocation()

  const held = waiting > 0 ? ` ${records(waiting)} safe on this device and will be sent then.` : ''

  return (
    <>
      {loginExpired ? (
        <p className="rc-alert" role="alert">
          <strong>Your sign-in has expired.</strong> Sign in again before the next game.{held}{' '}
          <Link to="/login" state={{ from: location.pathname }} className="link-accent">Sign in</Link>
        </p>
      ) : !online ? (
        <p className="rc-alert" role="alert">
          <strong>No internet connection.</strong> Connect to Wi-Fi before starting a game.{held}
        </p>
      ) : (
        waiting > 0 && <p className="rc-note" role="status">Sending records… {waiting} left</p>
      )}
      {refused > 0 && (
        <p className="rc-alert" role="alert">
          <strong>{records(refused)} not accepted by the server.</strong> They are kept on this device. Tell
          the research team, and do not clear this browser's data.{' '}
          <button
            type="button"
            className="link-accent"
            onClick={() => void analytics.retryRefusedWrites().then(recount)}
          >
            Try again
          </button>
        </p>
      )}
    </>
  )
}

function records(n: number): string {
  return n === 1 ? '1 record is' : `${n} records are`
}
