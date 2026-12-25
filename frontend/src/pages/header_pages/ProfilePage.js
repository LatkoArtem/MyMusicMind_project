import { useTranslation } from "react-i18next";
import "./styles/ProfilePage.css";

const ProfilePage = ({ profile }) => {
  const { t } = useTranslation();
  const avatar = profile?.images?.[0]?.url;

  return (
    <div className="ProfileEditContainer">
      <h2>{t("title")}</h2>
      <form className="ProfileForm">
        <div className="AvatarDisplay">
          {avatar ? (
            <img src={avatar} alt="Avatar" className="AvatarPreview" />
          ) : (
            <div className="AvatarPlaceholder">{t("noAvatar")}</div>
          )}
        </div>

        <label>
          {t("displayName")}:
          <input type="text" value={profile?.display_name || ""} disabled />
        </label>

        <label>
          {t("email")}:
          <input type="email" value={profile?.email || ""} disabled />
        </label>
      </form>
    </div>
  );
};

export default ProfilePage;
