* Preparar el descargador sin modificar la instalación del equipo.
version 17
args first last manifest
if "`manifest'" == "" local manifest "spec/sources.csv"
confirm file "`manifest'"
confirm file "code/download/fetch.py"
capture mkdir ".tools"
local root = subinstr("`c(pwd)'", "\", "/", .)
local python : environment YARPUY_PYTHON
if "`python'" == "" & "`c(os)'" == "Windows" {
    local python "`root'/.tools/python.exe"
    if !fileexists("`python'") {
        copy "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip" ".tools/python.zip", replace
        java:
        import java.nio.file.*;
        import java.security.MessageDigest;
        byte[] archive = Files.readAllBytes(Paths.get(Macro.getLocal("root"), ".tools", "python.zip"));
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(archive);
        StringBuilder hex = new StringBuilder();
        for (byte b : digest) hex.append(String.format("%02x", b & 255));
        Macro.setLocal("checksum",hex.toString());
        end
        if "`checksum'" != "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3" {
            display as error "Revise la descarga de Python. La suma SHA-256 no coincide."
            exit 459
        }
        quietly cd ".tools"
        capture noisily unzipfile python.zip, replace
        local rc = _rc
        quietly cd "`root'"
        if `rc' exit `rc'
    }
}
if "`python'" == "" local python "python3"

* Java espera el resultado incluso en modo por lotes. Solo se descargan archivos.
java:
import java.io.File;
File rootDir = new File(Macro.getLocal("root"));
ProcessBuilder job = new ProcessBuilder(Macro.getLocal("python"), "code/download/fetch.py",
    Macro.getLocal("first"), Macro.getLocal("last"), Macro.getLocal("manifest"));
job.directory(rootDir);
job.redirectErrorStream(true);
job.redirectOutput(new File(rootDir, ".tools/download.log"));
Macro.setLocal("rc", String.valueOf(job.start().waitFor()));
end
type ".tools/download.log"
if `rc' != 0 exit 601
