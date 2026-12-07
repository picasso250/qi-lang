#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <stddef.h>
#include <stdio.h>
#define S(t) printf(#t " size=%zu\n",sizeof(t))
#define O(t,m) printf(#t "." #m "=%zu\n",offsetof(t,m))
int main(void) {
 O(EVENT_TRACE_LOGFILEW,CurrentEvent); S(EVENT_TRACE_LOGFILEW); O(EVENT_TRACE_LOGFILEW,LoggerName); O(EVENT_TRACE_LOGFILEW,ProcessTraceMode); O(EVENT_TRACE_LOGFILEW,EventRecordCallback); O(EVENT_TRACE_LOGFILEW,Context); O(EVENT_TRACE_LOGFILEW,EventsLost); O(EVENT_TRACE_LOGFILEW,BufferCallback); O(EVENT_TRACE_LOGFILEW,LogfileHeader); O(TRACE_LOGFILE_HEADER,EventsLost);
 S(EVENT_RECORD); O(EVENT_RECORD,EventHeader); O(EVENT_RECORD,UserDataLength); O(EVENT_RECORD,UserData); O(EVENT_RECORD,UserContext);
 O(EVENT_RECORD,EventHeader.ProcessId); O(EVENT_RECORD,EventHeader.TimeStamp); O(EVENT_RECORD,EventHeader.ProviderId); O(EVENT_RECORD,EventHeader.EventDescriptor.Id); O(EVENT_RECORD,EventHeader.EventDescriptor.Version);
 S(EVENT_HEADER); O(EVENT_HEADER,ProviderId); O(EVENT_HEADER,EventDescriptor); O(EVENT_HEADER,ProcessId); O(EVENT_HEADER,TimeStamp);
 S(EVENT_DESCRIPTOR); O(EVENT_DESCRIPTOR,Id); O(EVENT_DESCRIPTOR,Version);
 S(EVENT_TRACE_PROPERTIES); O(EVENT_TRACE_PROPERTIES,Wnode); O(EVENT_TRACE_PROPERTIES,BufferSize); O(EVENT_TRACE_PROPERTIES,MinimumBuffers); O(EVENT_TRACE_PROPERTIES,MaximumBuffers); O(EVENT_TRACE_PROPERTIES,LogFileMode); O(EVENT_TRACE_PROPERTIES,FlushTimer); O(EVENT_TRACE_PROPERTIES,LoggerNameOffset); O(EVENT_TRACE_PROPERTIES,LogFileNameOffset); O(EVENT_TRACE_PROPERTIES,EventsLost); O(EVENT_TRACE_PROPERTIES,RealTimeBuffersLost);
 S(WNODE_HEADER); O(WNODE_HEADER,BufferSize); O(WNODE_HEADER,Flags); O(WNODE_HEADER,ClientContext);
}
