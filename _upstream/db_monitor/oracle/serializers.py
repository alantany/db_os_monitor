from rest_framework import serializers
from .models import *


class SafeIntegerField(serializers.IntegerField):
    """安全的整数字段，可以处理字符串和 None 值"""
    def to_representation(self, value):
        if value is None:
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            try:
                return int(value)
            except (ValueError, TypeError):
                # 如果无法转换，返回 None（而不是抛出异常）
                return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

class OracleStatSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleStat
        fields = '__all__'

class OracleStatHisSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleStatHis
        fields = '__all__'

class OracleTableSpaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleTableSpace
        fields = '__all__'

class OracleTableSpaceHisSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleTableSpaceHis
        fields = '__all__'

class OracleTableSpaceLargeObjectSerializer(serializers.Serializer):
    OWNER = serializers.CharField()
    SEGMENT_NAME = serializers.CharField()
    GBYTES = serializers.FloatField()

class OracleTableSpaceDayUsedSerializer(serializers.Serializer):
    M_DATE = serializers.CharField()
    NAME = serializers.CharField()
    USED_MB = serializers.FloatField()

class OracleTempTableSpaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleTempTableSpace
        fields = '__all__'

class OracleTempTableSpaceHisSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleTempTableSpaceHis
        fields = '__all__'

class OracleTempTableSpaceSessionUsedSerializer(serializers.Serializer):
    SID = serializers.IntegerField()
    USERNAME = serializers.CharField()
    OSUSER = serializers.CharField()
    SPID = serializers.IntegerField()
    MODULE = serializers.CharField()
    PROGRAM = serializers.CharField()
    MB_USED = serializers.FloatField()
    TABLESPACE = serializers.CharField()
    SORT_OPS = serializers.IntegerField()

class OracleUndoTableSpaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleUndoTableSpace
        fields = '__all__'

class OracleUndoTableSpaceHisSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleUndoTableSpaceHis
        fields = '__all__'

class OracleUndoTableSpaceUsedSerializer(serializers.Serializer):
    TABLESPACE_NAME = serializers.CharField()
    STATUS = serializers.CharField()
    MB = serializers.FloatField()

class OracleUndoTableSpaceSessionUsedSerializer(serializers.Serializer):
    SID = serializers.IntegerField()
    RBS = serializers.CharField()
    ORACLE_USER = serializers.CharField()
    CLIENT_USER = serializers.CharField()
    UNIX_USER = serializers.CharField()
    PROGRAM = serializers.CharField()
    UNIX_PID = serializers.IntegerField()
    UNDO_MB = serializers.FloatField()
    LOGIN_TIME = serializers.CharField()
    LAST_TXN = serializers.CharField()
    TRANSACTION_STARTTIME = serializers.CharField()

class OracleTableStatsSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleTableStats
        fields = '__all__'

class OracleControlFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleControlFile
        fields = '__all__'

class OracleRedoLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleRedoLog
        fields = '__all__'

class OracleRedoSwitchSerializer(serializers.Serializer):
    STAT_DATE = serializers.CharField()
    LOG_COUNT = serializers.IntegerField()

class OracleTopSegmentSerializer(serializers.Serializer):
    OWNER = serializers.CharField()
    SEGMENT_NAME = serializers.CharField()
    PARTITION_NAME = serializers.CharField()
    SEGMENT_TYPE = serializers.CharField()
    TABLESPACE_NAME = serializers.CharField()
    SEGMENT_SIZE = serializers.FloatField()
    RN = serializers.IntegerField()

class OracleSequenceUsedSerializer(serializers.Serializer):
    SEQUENCE_OWNER = serializers.CharField()
    SEQUENCE_NAME = serializers.CharField()
    MIN_VALUE = serializers.IntegerField()
    MAX_VALUE = serializers.CharField()
    INCREMENT_BY = serializers.IntegerField()
    CYCLE_FLAG = serializers.CharField()
    ORDER_FLAG = serializers.CharField()
    CACHE_SIZE = serializers.IntegerField()
    LAST_NUMBER = serializers.IntegerField()

class OracleUserSerializer(serializers.Serializer):
    USERNAME = serializers.CharField()
    PROFILE = serializers.CharField()
    CREATED = serializers.CharField()
    ACCOUNT_STATUS = serializers.CharField()
    LOCK_DATE = serializers.CharField()
    EXPIRY_DATE = serializers.CharField()
    DEFAULT_TABLESPACE = serializers.CharField()
    TEMPORARY_TABLESPACE = serializers.CharField()

class OracleProfileSerializer(serializers.Serializer):
    PROFILE = serializers.CharField()
    RESOURCE_NAME = serializers.CharField()
    RESOURCE_TYPE = serializers.CharField()
    LIMIT = serializers.CharField()

class OracleUserRoleSerializer(serializers.Serializer):
    GRANTEE = serializers.CharField()
    GRANTED_ROLE = serializers.CharField()
    ADMIN_OPTION = serializers.CharField()

class OracleUserGrantSerializer(serializers.Serializer):
    GRANTEE = serializers.CharField()
    PRIVILEGE = serializers.CharField()
    ADMIN_OPTION = serializers.CharField()

class OracleActiveSessionSerializer(serializers.Serializer):
    LOGON_TIME = serializers.CharField(allow_null=True, allow_blank=True)
    SID = SafeIntegerField(allow_null=True)
    SQL_ID = serializers.CharField(allow_null=True, allow_blank=True)
    EVENT = serializers.CharField(allow_null=True, allow_blank=True)
    BLOCKING_SESSION = SafeIntegerField(allow_null=True)
    USERNAME = serializers.CharField(allow_null=True, allow_blank=True)
    OSUSER = serializers.CharField(allow_null=True, allow_blank=True)
    PROCESS = serializers.CharField(allow_null=True, allow_blank=True)
    MACHINE = serializers.CharField(allow_null=True, allow_blank=True)
    PROGRAM = serializers.CharField(allow_null=True, allow_blank=True)
    MODULE = serializers.CharField(allow_null=True, allow_blank=True)
    SQL_TEXT = serializers.CharField(allow_null=True, allow_blank=True)
    LAST_LOAD_TIME = serializers.CharField(allow_null=True, allow_blank=True)
    LAST_ACTIVE_TIME = serializers.CharField(allow_null=True, allow_blank=True)
    OWNER = serializers.CharField(allow_null=True, allow_blank=True)
    OBJECT_NAME = serializers.CharField(allow_null=True, allow_blank=True)
    LAST_CALL_ET = SafeIntegerField(allow_null=True)
    SQL_CHILD_NUMBER = SafeIntegerField(allow_null=True)
    OBJECT_TYPE = serializers.CharField(allow_null=True, allow_blank=True)
    PGA_ALLOC_MEM = SafeIntegerField(allow_null=True)
    P1 = SafeIntegerField(allow_null=True)
    P2 = SafeIntegerField(allow_null=True)
    P3 = SafeIntegerField(allow_null=True)
    KILLSTR = serializers.CharField(allow_null=True, allow_blank=True)
    KILL_SH = serializers.CharField(allow_null=True, allow_blank=True)

class OracleBlockingSessionSerializer(serializers.Serializer):
    LOGON_TIME = serializers.CharField(allow_null=True, allow_blank=True)
    SID = SafeIntegerField(allow_null=True)
    SQL_ID = serializers.CharField(allow_null=True, allow_blank=True)
    EVENT = serializers.CharField(allow_null=True, allow_blank=True)
    BLOCKING_SESSION = SafeIntegerField(allow_null=True)
    USERNAME = serializers.CharField(allow_null=True, allow_blank=True)
    OSUSER = serializers.CharField(allow_null=True, allow_blank=True)
    MACHINE = serializers.CharField(allow_null=True, allow_blank=True)
    PROGRAM = serializers.CharField(allow_null=True, allow_blank=True)
    MODULE = serializers.CharField(allow_null=True, allow_blank=True)
    SQL_TEXT = serializers.CharField(allow_null=True, allow_blank=True)
    OWNER = serializers.CharField(allow_null=True, allow_blank=True)
    OBJECT_NAME = serializers.CharField(allow_null=True, allow_blank=True)
    OBJECT_TYPE = serializers.CharField(allow_null=True, allow_blank=True)

class OracleTopSqlSerializer(serializers.Serializer):
    COL1 = serializers.CharField()
    COL2 = serializers.CharField()
    COL3 = serializers.CharField()
    COL4 = serializers.CharField()
    COL5 = serializers.CharField()
    COL6 = serializers.CharField()
    COL7 = serializers.CharField()
    COL8 = serializers.CharField()
    COL9 = serializers.CharField()
    COL10 = serializers.CharField()
    COL11 = serializers.CharField()
    COL12 = serializers.CharField()

class OracleSnapListSerializer(serializers.Serializer):
    DBID = serializers.IntegerField()
    SNAP_STARTUP_TIME = serializers.CharField()
    BEGIN_INTERVAL_TIME = serializers.CharField()
    END_INTERVAL_TIME = serializers.CharField()
    SNAP_ID = serializers.CharField()
    INSTANCE_NUMBER = serializers.CharField()

class OracleReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = OracleReport
        fields = '__all__'
