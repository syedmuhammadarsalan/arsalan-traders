"""Reset the local owner account while the shop server is stopped."""
import getpass
import secrets
import time
import server as s

def main():
    if not s.DB.is_file():
        raise SystemExit("No existing shop database found. Start the shop first.")
    with s.connect() as c:
        owner=c.execute("SELECT name FROM users WHERE role='owner'").fetchone()
        if not owner:
            raise SystemExit("No owner account found. Start the shop to create one.")
        print("Owner username:",owner[0])
        print("Close all running copies of Arsalan Traders before proceeding.")
        if input("Type RESET to continue: ")!="RESET": return
        print("Your typing will be invisible for privacy.")
        new=getpass.getpass("New password (12+ characters): ")
        if new!=getpass.getpass("Confirm password: "):
            raise SystemExit("Passwords do not match.")
        salt=secrets.token_bytes(16)
        digest=s.password(new,salt)
        s.snapshot(c,'before-reset-'+str(time.time_ns()))
        c.execute("UPDATE users SET salt=?,digest=? WHERE name=?",(salt,digest,owner[0]))
        print("Password reset. Open Start.bat and sign in again.")

if __name__=='__main__':
    main()
