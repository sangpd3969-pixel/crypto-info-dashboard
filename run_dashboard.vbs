Set objShell = CreateObject("WScript.Shell")
Set objFSO = CreateObject("Scripting.FileSystemObject")
strFolder = objFSO.GetParentFolderName(WScript.ScriptFullName)
strPython = "C:\Users\sangho\AppData\Local\Programs\Python\Python312\pythonw.exe"
strScript = """" & strFolder & "\app.py" & """"
objShell.CurrentDirectory = strFolder

' 이미 켜져 있는지 확인 (포트 5001 응답 여부)
Set objHTTP = CreateObject("MSXML2.XMLHTTP")
serverAlreadyRunning = False
On Error Resume Next
objHTTP.Open "GET", "http://127.0.0.1:5001/", False
objHTTP.Send
If Err.Number = 0 And objHTTP.Status = 200 Then
    serverAlreadyRunning = True
End If
On Error Goto 0

If Not serverAlreadyRunning Then
    objShell.Run """" & strPython & """ " & strScript, 0, False
    WScript.Sleep 2500
End If

objShell.Run "http://127.0.0.1:5001", 1, False
