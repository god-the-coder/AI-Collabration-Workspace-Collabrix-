import { Link } from 'react-router-dom';
import useAuthStore from '../../store/authStore';
import { getUserProfilePath } from '../../lib/profileRoute';
import { getMediaUrl } from '../../utils/media';

// Consistent gradient background used for initials fallback across the app.
const DEFAULT_GRADIENT = 'bg-gradient-to-br from-indigo-500 to-violet-500';

const SIZE_CLASSES = {
  sm: 'h-8 w-8 text-[11px]',
  md: 'h-10 w-10 text-[13px]',
  lg: 'h-14 w-14 text-[18px] sm:h-16 sm:w-16 sm:text-[20px]',
};

const INTERACTIVE_CLASSES =
  'cursor-pointer transition-all hover:ring-2 hover:ring-indigo-500/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500';

// Renders a workspace/user logo image when available, otherwise falls back
// to a gradient circle showing the name's initials. When `userId` is provided,
// clicking navigates to that user's profile without bubbling to parent cards.
export default function Avatar({
  src,
  initials,
  name,
  userId,
  onClick,
  stopPropagation = true,
  size = 'md',
  rounded = 'rounded-2xl',
  className = '',
}) {
  const currentUserId = useAuthStore((state) => state.user?.id);
  const sizeClass = SIZE_CLASSES[size] || SIZE_CLASSES.md;
  const resolvedSrc = getMediaUrl(src);
  const profilePath = getUserProfilePath(userId, currentUserId);
  const label = name ? `View ${name}'s profile` : 'View user profile';

  const handleClick = (e) => {
    if (stopPropagation) {
      e.stopPropagation();
    }
    onClick?.(e);
  };

  const content = resolvedSrc ? (
    <img
      src={resolvedSrc}
      alt={name || 'Avatar'}
      loading="lazy"
      decoding="async"
      className={`shrink-0 ${rounded} object-cover ${sizeClass} ${profilePath || onClick ? '' : className}`}
    />
  ) : (
    <div
      className={`flex shrink-0 items-center justify-center ${rounded} ${DEFAULT_GRADIENT} font-bold text-white ${sizeClass} ${profilePath || onClick ? '' : className}`}
    >
      {initials || '?'}
    </div>
  );

  if (profilePath) {
    return (
      <Link
        to={profilePath}
        onClick={handleClick}
        aria-label={label}
        title={label}
        className={`inline-flex shrink-0 ${rounded} ${INTERACTIVE_CLASSES} ${className}`}
      >
        {content}
      </Link>
    );
  }

  if (onClick) {
    return (
      <button
        type="button"
        onClick={handleClick}
        aria-label={name || 'Avatar'}
        className={`inline-flex shrink-0 ${rounded} ${INTERACTIVE_CLASSES} ${className}`}
      >
        {content}
      </button>
    );
  }

  return content;
}
