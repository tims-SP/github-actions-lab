#[cfg(any(target_os="linux",target_os="android"))]
pub mod api {
    use std::ffi::CStr;
    pub fn clock()->u64 { unsafe { let mut t:libc::timespec=std::mem::zeroed(); assert_eq!(libc::clock_gettime(libc::CLOCK_MONOTONIC,&mut t),0);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64 } }
    pub fn cpus()->u32 { unsafe{libc::sysconf(libc::_SC_NPROCESSORS_ONLN).try_into().unwrap()} }
    #[cfg(target_os="linux")] pub fn probe()->u32 {unsafe{libc::getpid() as u32}}
    #[cfg(target_os="android")] pub fn probe()->u32 {unsafe{ndk_sys::android_get_device_api_level() as u32}}
    pub fn info()->String {unsafe{let mut u:libc::utsname=std::mem::zeroed();assert_eq!(libc::uname(&mut u),0);format!("{} {}",CStr::from_ptr(u.sysname.as_ptr()).to_string_lossy(),CStr::from_ptr(u.release.as_ptr()).to_string_lossy())}}
}
#[cfg(target_os="windows")]
pub mod api {
    use windows_sys::Win32::{System::{SystemInformation::{GetTickCount64,GetSystemInfo,SYSTEM_INFO},Threading::GetCurrentProcessId},Globalization::GetUserDefaultLocaleName};
    pub fn clock()->u64 {unsafe{GetTickCount64()*1_000_000}}
    pub fn cpus()->u32 {unsafe{let mut info:SYSTEM_INFO=std::mem::zeroed();GetSystemInfo(&mut info);info.dwNumberOfProcessors}}
    pub fn probe()->u32 {unsafe{GetCurrentProcessId()}}
    pub fn info()->String {unsafe{let mut b=[0u16;85];let n=GetUserDefaultLocaleName(b.as_mut_ptr(),b.len() as i32);assert!(n>1);String::from_utf16(&b[..n as usize-1]).unwrap()}}
}
#[cfg(target_vendor="apple")]
pub mod api {
    use objc2_foundation::NSProcessInfo;
    pub fn clock()->u64 {(NSProcessInfo::processInfo().systemUptime()*1e9) as u64}
    pub fn cpus()->u32{NSProcessInfo::processInfo().activeProcessorCount() as u32}
    #[cfg(target_os="macos")] pub fn probe()->u32{NSProcessInfo::processInfo().processIdentifier() as u32}
    #[cfg(target_os="ios")] pub fn probe()->u32{let mtm=objc2::MainThreadMarker::new().unwrap();(objc2_ui_kit::UIDevice::currentDevice(mtm).userInterfaceIdiom().0 as u32)+1}
    #[cfg(target_os="macos")] pub fn info()->String{NSProcessInfo::processInfo().operatingSystemVersionString().to_string()}
    #[cfg(target_os="ios")] pub fn info()->String{let mtm=objc2::MainThreadMarker::new().unwrap();objc2_ui_kit::UIDevice::currentDevice(mtm).systemVersion().to_string()}
}
pub fn checksum(bytes: &[u8])->u32 {bytes.iter().map(|x| *x as u32).sum()}
